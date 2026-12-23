"""PostgreSQL-backed Conversation Manager for Origin B (Phase C6 Option A).

Stores ONLY HMAC-SHA256 `owner_session_hash` and opaque public `conv_*` keys.
Enforces ownership, expiration, bounded history windows, and minimal non-PII context.
"""

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models.scholarships import AssistantConversation, AssistantMessage
from shared.common.constants import ALLOWED_PROFILE_FIELDS, DISALLOWED_PII_FIELDS
from shared.common.enums import Language

_DISALLOWED_CONTEXT_SECRET_KEYS: frozenset[str] = frozenset(
    {
        "password",
        "passwd",
        "otp",
        "cvv",
        "secret",
        "api_key",
        "token",
        "access_token",
        "session_token",
        "credit_card",
        "debit_card",
    }
)


def generate_conversation_key() -> str:
    return f"conv_{secrets.token_urlsafe(16)}"


def sanitize_context_attributes(raw: dict[str, Any]) -> dict[str, Any]:
    """Keep ONLY allowlisted non-PII eligibility attributes inside conversation context."""
    cleaned: dict[str, Any] = {}
    for key, value in raw.items():
        if key in DISALLOWED_PII_FIELDS or key not in ALLOWED_PROFILE_FIELDS:
            continue
        if value is None:
            continue
        if key == "extra_scheme_attributes" and isinstance(value, dict):
            extra = {
                ek: ev
                for ek, ev in value.items()
                if ek.casefold() not in DISALLOWED_PII_FIELDS
                and ek.casefold() not in _DISALLOWED_CONTEXT_SECRET_KEYS
                and ev is not None
            }
            if extra:
                cleaned[key] = extra
        else:
            cleaned[key] = value
    return cleaned


def merge_context_attributes(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    merged = dict(existing or {})
    sanitized = sanitize_context_attributes(incoming)
    for key, value in sanitized.items():
        if key == "extra_scheme_attributes" and isinstance(value, dict):
            current_extra = dict(merged.get("extra_scheme_attributes") or {})
            current_extra.update(value)
            merged["extra_scheme_attributes"] = current_extra
        else:
            merged[key] = value
    return merged


class ConversationManager:
    """Async repository/lifecycle manager for `assistant_conversations` & `assistant_messages`."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        ttl_days: int = 7,
        max_history_turns: int = 8,
    ) -> None:
        self._session = session
        self._ttl_days = ttl_days
        self._max_history_turns = max_history_turns

    async def get_or_create(
        self,
        *,
        owner_session_hash: str,
        conversation_key: str | None,
        language: Language,
    ) -> AssistantConversation:
        now = datetime.now(UTC)
        if conversation_key is None:
            conv = AssistantConversation(
                conversation_key=generate_conversation_key(),
                owner_session_hash=owner_session_hash,
                language=language.value,
                context_attributes={},
                message_count=0,
                created_at=now,
                updated_at=now,
                expires_at=now + timedelta(days=self._ttl_days),
            )
            self._session.add(conv)
            await self._session.flush()
            return conv

        stmt = select(AssistantConversation).where(
            AssistantConversation.conversation_key == conversation_key.strip(),
            AssistantConversation.owner_session_hash == owner_session_hash,
            AssistantConversation.expires_at > now,
        )
        conv = (await self._session.execute(stmt)).scalar_one_or_none()
        if conv is None:
            raise AppError(
                code="CONVERSATION_NOT_FOUND",
                message="Conversation not found or expired.",
                status_code=404,
                retryable=False,
            )
        return conv

    async def get_owned(
        self, *, owner_session_hash: str, conversation_key: str
    ) -> AssistantConversation:
        now = datetime.now(UTC)
        stmt = select(AssistantConversation).where(
            AssistantConversation.conversation_key == conversation_key.strip(),
            AssistantConversation.owner_session_hash == owner_session_hash,
            AssistantConversation.expires_at > now,
        )
        conv = (await self._session.execute(stmt)).scalar_one_or_none()
        if conv is None:
            raise AppError(
                code="CONVERSATION_NOT_FOUND",
                message="Conversation not found or expired.",
                status_code=404,
                retryable=False,
            )
        return conv

    async def list_owned(self, *, owner_session_hash: str, limit: int = 20) -> list[AssistantConversation]:
        now = datetime.now(UTC)
        stmt = (
            select(AssistantConversation)
            .where(
                AssistantConversation.owner_session_hash == owner_session_hash,
                AssistantConversation.expires_at > now,
            )
            .order_by(AssistantConversation.updated_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_recent_messages(
        self, conversation: AssistantConversation
    ) -> list[AssistantMessage]:
        stmt = (
            select(AssistantMessage)
            .where(AssistantMessage.conversation_id == conversation.id)
            .order_by(AssistantMessage.created_at.desc())
            .limit(self._max_history_turns * 2)
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        rows.reverse()
        return rows

    async def get_all_messages(self, conversation: AssistantConversation) -> list[AssistantMessage]:
        stmt = (
            select(AssistantMessage)
            .where(AssistantMessage.conversation_id == conversation.id)
            .order_by(AssistantMessage.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def append_turn(
        self,
        *,
        conversation: AssistantConversation,
        user_message: str,
        assistant_message: str,
        language: Language,
        detected_intent: str,
        merged_context: dict[str, Any],
        assistant_metadata: dict[str, Any],
    ) -> None:
        now = datetime.now(UTC)
        self._session.add(
            AssistantMessage(
                conversation_id=conversation.id,
                role="user",
                content=user_message[:1000],
                language=language.value,
                detected_intent=detected_intent,
                metadata_json={},
                created_at=now,
            )
        )
        self._session.add(
            AssistantMessage(
                conversation_id=conversation.id,
                role="assistant",
                content=assistant_message[:4000],
                language=language.value,
                detected_intent=detected_intent,
                metadata_json=assistant_metadata,
                created_at=now + timedelta(microseconds=1),
            )
        )
        conversation.language = language.value
        conversation.last_intent = detected_intent
        conversation.context_attributes = merged_context
        conversation.message_count += 2
        conversation.updated_at = now
        conversation.expires_at = now + timedelta(days=self._ttl_days)
        await self._session.flush()

    async def delete_owned(self, *, owner_session_hash: str, conversation_key: str) -> None:
        conv = await self.get_owned(
            owner_session_hash=owner_session_hash,
            conversation_key=conversation_key,
        )
        await self._session.delete(conv)
        await self._session.flush()

    async def purge_expired(self) -> int:
        now = datetime.now(UTC)
        result = await self._session.execute(
            delete(AssistantConversation).where(AssistantConversation.expires_at <= now)
        )
        return int(result.rowcount or 0)
