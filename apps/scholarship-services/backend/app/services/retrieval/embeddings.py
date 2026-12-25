"""Configurable embedding provider abstraction with strict 768-dim validation.

No API keys are ever logged or included in exception messages.
Vectors are NEVER silently truncated or padded; output dimension mismatches
and zero-norm vectors always fail loudly with `EmbeddingDimensionError`.
All external embedding calls use bounded batch sizes (default: 50) and
strictly enforce HTTPS endpoints.
"""

import asyncio
import math
from typing import Any, Protocol
from urllib.parse import urlsplit

import httpx

from app.core.config import Settings
from app.models.scholarships import EMBEDDING_DIMENSION

DEFAULT_EMBEDDING_BATCH_SIZE = 50
_TRANSIENT_HTTP_STATUSES: frozenset[int] = frozenset({429, 500, 502, 503, 504})


class EmbeddingError(RuntimeError):
    """Raised when an embedding provider request fails safely."""


class EmbeddingDimensionError(EmbeddingError):
    """Raised when returned vector dimensions or values are invalid."""


class EmbeddingProvider(Protocol):
    @property
    def provider_name(self) -> str: ...

    @property
    def model_name(self) -> str: ...

    @property
    def model_version(self) -> str: ...

    @property
    def dimension(self) -> int: ...

    @property
    def is_enabled(self) -> bool: ...

    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


def _validate_https_base_url(raw_url: str, *, setting_name: str) -> str:
    cleaned = raw_url.strip()
    if not cleaned or any(ch.isspace() for ch in cleaned):
        raise EmbeddingError(f"{setting_name} must be a valid https:// URL.")
    parsed = urlsplit(cleaned)
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise EmbeddingError(f"{setting_name} must use the https:// scheme with a valid host.")
    if parsed.username is not None or parsed.password is not None:
        raise EmbeddingError(f"{setting_name} must not embed credentials in the URL.")
    return cleaned.rstrip("/")


def _iter_batches(items: list[str], batch_size: int) -> list[list[str]]:
    if batch_size < 1:
        raise EmbeddingError("batch_size must be >= 1.")
    return [items[i : i + batch_size] for i in range(0, len(items), batch_size)]


def validate_embedding_vector(vector: Any, expected_dim: int = EMBEDDING_DIMENSION) -> list[float]:
    """Validate that an embedding is an exact-length non-zero list of finite floats.

    Never truncates or pads vectors. Rejects zero-norm vectors because pgvector
    cosine distance against a zero vector evaluates to NaN.
    """
    if not isinstance(vector, (list, tuple)):
        raise EmbeddingDimensionError("Embedding output must be a sequence of numbers.")
    if len(vector) != expected_dim:
        raise EmbeddingDimensionError(
            f"Embedding dimension mismatch: expected {expected_dim}, got {len(vector)}."
        )
    result: list[float] = []
    norm_sq = 0.0
    for item in vector:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise EmbeddingDimensionError("Embedding elements must be numeric.")
        val = float(item)
        if not math.isfinite(val):
            raise EmbeddingDimensionError("Embedding elements must be finite floats.")
        result.append(val)
        norm_sq += val * val
    if norm_sq == 0.0:
        raise EmbeddingDimensionError("Embedding vector must not be all zeros (zero norm).")
    return result


class DisabledEmbeddingProvider:
    """Default safe provider when SCHOLARSHIPS_EMBEDDING_PROVIDER=none."""

    def __init__(self, dimension: int = EMBEDDING_DIMENSION) -> None:
        self._dimension = dimension

    @property
    def provider_name(self) -> str:
        return "none"

    @property
    def model_name(self) -> str:
        return ""

    @property
    def model_version(self) -> str:
        return ""

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def is_enabled(self) -> bool:
        return False

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise EmbeddingError("Embedding provider is disabled (SCHOLARSHIPS_EMBEDDING_PROVIDER=none).")


async def _post_with_retries(
    *,
    client: httpx.AsyncClient,
    url: str,
    headers: dict[str, str],
    json_payload: dict[str, Any],
    max_retries: int,
    provider_label: str,
) -> dict[str, Any]:
    last_error = "unknown"
    for attempt in range(max_retries + 1):
        try:
            response = await client.post(url, headers=headers, json=json_payload)
        except httpx.TimeoutException:
            last_error = "timeout"
            if attempt < max_retries:
                await asyncio.sleep(0.25 * (2**attempt))
                continue
            raise EmbeddingError(f"{provider_label} embedding request timed out.") from None
        except httpx.RequestError as exc:
            last_error = type(exc).__name__
            if attempt < max_retries:
                await asyncio.sleep(0.25 * (2**attempt))
                continue
            raise EmbeddingError(
                f"{provider_label} embedding request failed ({last_error})."
            ) from None

        if response.status_code in _TRANSIENT_HTTP_STATUSES and attempt < max_retries:
            await asyncio.sleep(0.25 * (2**attempt))
            continue

        if response.status_code >= 400:
            raise EmbeddingError(
                f"{provider_label} embedding API returned HTTP {response.status_code}."
            )

        try:
            data = response.json()
        except ValueError:
            raise EmbeddingError(f"{provider_label} embedding API returned invalid JSON.") from None

        if not isinstance(data, dict):
            raise EmbeddingError(f"{provider_label} embedding API returned unexpected payload.")
        return data

    raise EmbeddingError(f"{provider_label} embedding request failed ({last_error}).")


class GeminiEmbeddingProvider:
    """Google Gemini REST embedding adapter requiring HTTPS and explicit 768-dim output."""

    _DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str,
        model_version: str = "v1",
        dimension: int = EMBEDDING_DIMENSION,
        base_url: str = "",
        batch_size: int = DEFAULT_EMBEDDING_BATCH_SIZE,
        timeout_seconds: float = 15.0,
        max_retries: int = 2,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not api_key.strip():
            raise EmbeddingError("SCHOLARSHIPS_EMBEDDING_API_KEY is required for gemini provider.")
        if not model_name.strip():
            raise EmbeddingError("SCHOLARSHIPS_EMBEDDING_MODEL is required for gemini provider.")
        if dimension != EMBEDDING_DIMENSION:
            raise EmbeddingDimensionError(
                f"Gemini adapter requires dimension {EMBEDDING_DIMENSION}, got {dimension}."
            )
        if batch_size < 1:
            raise EmbeddingError("batch_size must be >= 1.")
        effective_url = base_url.strip() or self._DEFAULT_BASE_URL
        self._base_url = _validate_https_base_url(
            effective_url, setting_name="SCHOLARSHIPS_EMBEDDING_BASE_URL"
        )
        self._api_key = api_key.strip()
        self._model_name = model_name.strip()
        self._model_version = model_version.strip() or "v1"
        self._dimension = dimension
        self._batch_size = batch_size
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._transport = transport

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def model_version(self) -> str:
        return self._model_version

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def is_enabled(self) -> bool:
        return True

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model_path = (
            self._model_name
            if self._model_name.startswith("models/")
            else f"models/{self._model_name}"
        )
        url = f"{self._base_url}/{model_path}:batchEmbedContents"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }
        results: list[list[float]] = []
        async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            for batch in _iter_batches(texts, self._batch_size):
                payload = {
                    "requests": [
                        {
                            "model": model_path,
                            "content": {"parts": [{"text": text}]},
                            "outputDimensionality": self._dimension,
                        }
                        for text in batch
                    ]
                }
                data = await _post_with_retries(
                    client=client,
                    url=url,
                    headers=headers,
                    json_payload=payload,
                    max_retries=self._max_retries,
                    provider_label="Gemini",
                )
                raw_embeddings = data.get("embeddings")
                if not isinstance(raw_embeddings, list) or len(raw_embeddings) != len(batch):
                    raise EmbeddingError(
                        "Gemini embedding response count did not match batch input count."
                    )
                for item in raw_embeddings:
                    results.append(
                        validate_embedding_vector(
                            item.get("values") if isinstance(item, dict) else None,
                            self._dimension,
                        )
                    )
        return results


class OpenAICompatibleEmbeddingProvider:
    """OpenAI-compatible `/embeddings` adapter requiring HTTPS and explicit 768-dim output."""

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str,
        base_url: str,
        model_version: str = "v1",
        dimension: int = EMBEDDING_DIMENSION,
        batch_size: int = DEFAULT_EMBEDDING_BATCH_SIZE,
        timeout_seconds: float = 15.0,
        max_retries: int = 2,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not api_key.strip():
            raise EmbeddingError(
                "SCHOLARSHIPS_EMBEDDING_API_KEY is required for openai_compatible provider."
            )
        if not model_name.strip():
            raise EmbeddingError(
                "SCHOLARSHIPS_EMBEDDING_MODEL is required for openai_compatible provider."
            )
        if dimension != EMBEDDING_DIMENSION:
            raise EmbeddingDimensionError(
                f"OpenAI-compatible adapter requires dimension {EMBEDDING_DIMENSION}, got {dimension}."
            )
        if batch_size < 1:
            raise EmbeddingError("batch_size must be >= 1.")
        self._base_url = _validate_https_base_url(
            base_url, setting_name="SCHOLARSHIPS_EMBEDDING_BASE_URL"
        )
        self._api_key = api_key.strip()
        self._model_name = model_name.strip()
        self._model_version = model_version.strip() or "v1"
        self._dimension = dimension
        self._batch_size = batch_size
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._transport = transport

    @property
    def provider_name(self) -> str:
        return "openai_compatible"

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def model_version(self) -> str:
        return self._model_version

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def is_enabled(self) -> bool:
        return True

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        url = (
            self._base_url
            if self._base_url.endswith("/embeddings")
            else f"{self._base_url}/embeddings"
        )
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }
        results: list[list[float]] = []
        async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            for batch in _iter_batches(texts, self._batch_size):
                payload = {
                    "model": self._model_name,
                    "input": batch,
                    "dimensions": self._dimension,
                }
                data = await _post_with_retries(
                    client=client,
                    url=url,
                    headers=headers,
                    json_payload=payload,
                    max_retries=self._max_retries,
                    provider_label="OpenAI-compatible",
                )
                raw_items = data.get("data")
                if not isinstance(raw_items, list) or len(raw_items) != len(batch):
                    raise EmbeddingError(
                        "OpenAI-compatible embedding response count mismatch."
                    )

                indexed: dict[int, list[float]] = {}
                for row in raw_items:
                    if not isinstance(row, dict):
                        raise EmbeddingError(
                            "OpenAI-compatible embedding response item must be an object."
                        )
                    idx = row.get("index")
                    if isinstance(idx, bool) or not isinstance(idx, int):
                        raise EmbeddingError(
                            "OpenAI-compatible embedding response item missing valid integer index."
                        )
                    if idx < 0 or idx >= len(batch):
                        raise EmbeddingError(
                            "OpenAI-compatible embedding response index out of range."
                        )
                    if idx in indexed:
                        raise EmbeddingError(
                            "OpenAI-compatible embedding response contains duplicate index."
                        )
                    indexed[idx] = validate_embedding_vector(row.get("embedding"), self._dimension)

                if len(indexed) != len(batch):
                    raise EmbeddingError(
                        "OpenAI-compatible embedding response indices are incomplete."
                    )
                for idx in range(len(batch)):
                    results.append(indexed[idx])
        return results


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    """Instantiate the configured embedding provider safely from typed settings."""
    provider = settings.scholarships_embedding_provider
    if provider == "none":
        return DisabledEmbeddingProvider(dimension=EMBEDDING_DIMENSION)
    if provider == "gemini":
        return GeminiEmbeddingProvider(
            api_key=settings.scholarships_embedding_api_key,
            model_name=settings.scholarships_embedding_model,
            model_version=settings.scholarships_embedding_version,
            dimension=settings.scholarships_embedding_dim,
            base_url=settings.scholarships_embedding_base_url,
            timeout_seconds=settings.scholarships_embedding_timeout_seconds,
            max_retries=settings.scholarships_embedding_max_retries,
        )
    if provider == "openai_compatible":
        return OpenAICompatibleEmbeddingProvider(
            api_key=settings.scholarships_embedding_api_key,
            model_name=settings.scholarships_embedding_model,
            model_version=settings.scholarships_embedding_version,
            base_url=settings.scholarships_embedding_base_url,
            dimension=settings.scholarships_embedding_dim,
            timeout_seconds=settings.scholarships_embedding_timeout_seconds,
            max_retries=settings.scholarships_embedding_max_retries,
        )
    raise EmbeddingError(f"Unsupported embedding provider '{provider}'.")
