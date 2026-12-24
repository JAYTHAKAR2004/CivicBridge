"""Configurable LLM provider abstraction for Phase C6 Response Composition.

Default is `DisabledLLMProvider` (`SCHOLARSHIPS_LLM_PROVIDER=none`) so CivicBridge
runs deterministically with ZERO paid API calls unless Gemini is explicitly enabled.
Gemini is used via LangChain (`langchain-google-genai`) ONLY for natural-language
explanation — never for eligibility decisions or ungrounded scholarship facts.
"""

import asyncio
import json
import time
from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import Settings


class LLMProviderError(RuntimeError):
    """Sanitized LLM provider failure (never contains API keys or raw headers)."""


class ComposedLLMDraft(BaseModel):
    """Strict structured output validated from the LLM explanation layer."""

    model_config = ConfigDict(extra="forbid")

    assistant_message: str = Field(min_length=1, max_length=4000)
    cited_urls: list[str] = Field(default_factory=list, max_length=20)
    follow_up_questions: list[str] = Field(default_factory=list, max_length=5)


@dataclass(frozen=True, slots=True)
class LLMGenerationResult:
    draft: ComposedLLMDraft
    provider_name: str
    model_name: str
    latency_ms: float
    input_tokens: int | None = None
    output_tokens: int | None = None


class AssistantLLMProvider(Protocol):
    @property
    def provider_name(self) -> str: ...

    @property
    def model_name(self) -> str: ...

    @property
    def is_enabled(self) -> bool: ...

    async def generate_explanation(
        self, *, system_prompt: str, user_payload: str
    ) -> LLMGenerationResult: ...


class DisabledLLMProvider:
    """Default safe provider when SCHOLARSHIPS_LLM_PROVIDER=none."""

    @property
    def provider_name(self) -> str:
        return "none"

    @property
    def model_name(self) -> str:
        return ""

    @property
    def is_enabled(self) -> bool:
        return False

    async def generate_explanation(
        self, *, system_prompt: str, user_payload: str
    ) -> LLMGenerationResult:
        raise LLMProviderError("LLM provider is disabled (SCHOLARSHIPS_LLM_PROVIDER=none).")


def parse_llm_draft_json(raw_text: str) -> ComposedLLMDraft:
    """Parse and strictly validate JSON output from an LLM response."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    try:
        data = json.loads(cleaned)
    except ValueError as exc:
        raise LLMProviderError("LLM returned non-JSON output.") from exc
    try:
        return ComposedLLMDraft.model_validate(data)
    except ValidationError as exc:
        raise LLMProviderError("LLM output failed structured schema validation.") from exc


class LangChainGeminiProvider:
    """Gemini provider backed by `langchain_google_genai.ChatGoogleGenerativeAI`."""

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str = "gemini-2.5-flash",
        timeout_seconds: float = 20.0,
        max_retries: int = 2,
        max_output_tokens: int = 1024,
        chat_model: object | None = None,
    ) -> None:
        if chat_model is None and not api_key.strip():
            raise LLMProviderError("SCHOLARSHIPS_GEMINI_API_KEY is required when provider=gemini.")
        if not model_name.strip():
            raise LLMProviderError("SCHOLARSHIPS_GEMINI_MODEL is required when provider=gemini.")
        self._model_name = model_name.strip()
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._max_output_tokens = max_output_tokens
        self._api_key = api_key.strip()
        self._chat_model = chat_model
        self._cached_client: object | None = chat_model

    def __repr__(self) -> str:
        return (
            f"LangChainGeminiProvider(model_name={self._model_name!r}, "
            f"timeout_seconds={self._timeout_seconds!r}, api_key='[REDACTED]')"
        )

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def is_enabled(self) -> bool:
        return True

    def _get_client(self):
        if self._cached_client is not None:
            return self._cached_client
        from langchain_google_genai import ChatGoogleGenerativeAI

        self._cached_client = ChatGoogleGenerativeAI(
            model=self._model_name,
            google_api_key=self._api_key,
            temperature=0.0,
            max_output_tokens=self._max_output_tokens,
            timeout=self._timeout_seconds,
            max_retries=self._max_retries,
        )
        return self._cached_client

    async def generate_explanation(
        self, *, system_prompt: str, user_payload: str
    ) -> LLMGenerationResult:
        from langchain_core.messages import HumanMessage, SystemMessage

        started = time.perf_counter()
        # Outer wall-clock timeout prevents stalled SDK retries from holding workers/connections (C6-07).
        outer_timeout = max(0.05, self._timeout_seconds * (self._max_retries + 1) + 2.0)
        try:
            client = self._get_client()
            response = await asyncio.wait_for(
                client.ainvoke(
                    [
                        SystemMessage(content=system_prompt),
                        HumanMessage(content=user_payload),
                    ]
                ),
                timeout=outer_timeout,
            )
        except TimeoutError:
            raise LLMProviderError("Gemini invocation timed out.") from None
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - sanitize external SDK failures
            raise LLMProviderError(f"Gemini invocation failed ({type(exc).__name__}).") from None

        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        content = getattr(response, "content", "")
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part) for part in content
            )
        draft = parse_llm_draft_json(str(content))

        usage = getattr(response, "usage_metadata", None)
        input_tokens = usage.get("input_tokens") if isinstance(usage, dict) else None
        output_tokens = usage.get("output_tokens") if isinstance(usage, dict) else None

        return LLMGenerationResult(
            draft=draft,
            provider_name=self.provider_name,
            model_name=self._model_name,
            latency_ms=latency_ms,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )


def build_llm_provider(settings: Settings) -> AssistantLLMProvider:
    """Instantiate the configured LLM provider safely (default: `none`)."""
    if settings.scholarships_llm_provider == "none":
        return DisabledLLMProvider()
    if settings.scholarships_llm_provider == "gemini":
        return LangChainGeminiProvider(
            api_key=settings.scholarships_gemini_api_key,
            model_name=settings.scholarships_gemini_model,
            timeout_seconds=settings.scholarships_llm_timeout_seconds,
            max_retries=settings.scholarships_llm_max_retries,
            max_output_tokens=settings.scholarships_llm_max_output_tokens,
        )
    raise LLMProviderError(f"Unsupported LLM provider '{settings.scholarships_llm_provider}'.")
