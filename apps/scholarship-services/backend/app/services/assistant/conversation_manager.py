"""PostgreSQL-backed Conversation Manager for Origin B (Phase C6 Option A).

Stores ONLY HMAC-SHA256 `owner_session_hash` and opaque public `conv_*` keys.
Enforces ownership, expiration, bounded history windows, and minimal non-PII context.
"""

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from shared.common.constants import ALLOWED_PROFILE_FIELDS, DISALLOWED_PII_FIELDS
from shared.common.enums import Language
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.core.exceptions import AppError
from app.models.scholarships import AssistantConversation, AssistantMessage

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


_DISALLOWED_CONTEXT_SECRET_SUBSTRINGS: tuple[str, ...] = (
    "aadhaar",
    "aadhar",
    "pan",
    "bank_account",
    "bank_acct",
    "ifsc",
    "upi",
    "password",
    "passwd",
    "passcode",
    "otp",
    "cvv",
    "secret",
    "api_key",
    "token",
    "credit_card",
    "debit_card",
    "phone",
    "mobile",
    "email",
    "ration_card",
    "dob",
    "date_of_birth",
    "address",
)


def _is_disallowed_extra_key(key: str) -> bool:
    lowered = key.casefold()
    if lowered in DISALLOWED_PII_FIELDS or lowered in _DISALLOWED_CONTEXT_SECRET_KEYS:
        return True
    return any(sub in lowered for sub in _DISALLOWED_CONTEXT_SECRET_SUBSTRINGS)


def generate_conversation_key() -> str:
    return f"conv_{secrets.token_urlsafe(16)}"


def sanitize_context_attributes(raw: dict[str, Any]) -> dict[str, Any]:
    """Keep ONLY allowlisted non-PII eligibility attributes inside conversation context (C6-06)."""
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
                if not _is_disallowed_extra_key(ek) and ev is not None
            }
            if extra:
                cleaned[key] = extra
        else:
            cleaned[key] = value
    return cleaned


def merge_context_attributes(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    """Merge explicit, validated attributes into conversation context (caller takes precedence)."""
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


def merge_inferred_context_attributes(
    existing: dict[str, Any], inferred: dict[str, Any]
) -> dict[str, Any]:
    """Merge high-confidence free-text extractions WITHOUT overwriting existing values.

    Ensures previously confirmed facts (including explicit `request.context` values
    from prior or current turns) are never silently overwritten by free-text inference.
    """
    merged = dict(existing or {})
    sanitized = sanitize_context_attributes(inferred)
    for key, value in sanitized.items():
        if key == "extra_scheme_attributes" and isinstance(value, dict):
            current_extra = dict(merged.get("extra_scheme_attributes") or {})
            for ek, ev in value.items():
                current_extra.setdefault(ek, ev)
            if current_extra:
                merged["extra_scheme_attributes"] = current_extra
        elif key not in merged:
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
        for_update: bool = False,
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
        if for_update:
            stmt = stmt.with_for_update()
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

    async def list_owned(
        self, *, owner_session_hash: str, limit: int = 20
    ) -> list[AssistantConversation]:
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
            .order_by(AssistantMessage.created_at.desc(), AssistantMessage.id.desc())
            .limit(self._max_history_turns * 2)
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        rows.reverse()
        return rows

    async def get_all_messages(
        self, conversation: AssistantConversation, *, limit: int = 200
    ) -> list[AssistantMessage]:
        """Return bounded ordered conversation history (C6-15)."""
        safe_limit = max(1, min(limit, 500))
        stmt = (
            select(AssistantMessage)
            .where(AssistantMessage.conversation_id == conversation.id)
            .order_by(AssistantMessage.created_at.asc(), AssistantMessage.id.asc())
            .limit(safe_limit)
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
        """Persist turn atomically under row lock, handling delete races cleanly (C6-05)."""
        now = datetime.now(UTC)
        # Ensure monotonic ordering strictly after any existing message timestamp for this row.
        latest_ts_stmt = (
            select(AssistantMessage.created_at)
            .where(AssistantMessage.conversation_id == conversation.id)
            .order_by(AssistantMessage.created_at.desc(), AssistantMessage.id.desc())
            .limit(1)
        )
        latest_ts = (await self._session.execute(latest_ts_stmt)).scalar_one_or_none()
        user_ts = max(now, latest_ts + timedelta(microseconds=2)) if latest_ts is not None else now
        assistant_ts = user_ts + timedelta(microseconds=1)

        try:
            self._session.add(
                AssistantMessage(
                    conversation_id=conversation.id,
                    role="user",
                    content=user_message[:1000],
                    language=language.value,
                    detected_intent=detected_intent,
                    metadata_json={},
                    created_at=user_ts,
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
                    created_at=assistant_ts,
                )
            )
            conversation.language = language.value
            conversation.last_intent = detected_intent
            conversation.context_attributes = merged_context
            conversation.message_count = AssistantConversation.message_count + 2  # type: ignore[assignment]
            conversation.updated_at = assistant_ts
            conversation.expires_at = assistant_ts + timedelta(days=self._ttl_days)
            await self._session.flush()
        except (StaleDataError, IntegrityError):
            await self._session.rollback()
            raise AppError(
                code="CONVERSATION_NOT_FOUND",
                message="Conversation was modified or deleted concurrently. Please retry.",
                status_code=404,
                retryable=True,
            ) from None

    async def delete_owned(self, *, owner_session_hash: str, conversation_key: str) -> None:
        conv = await self.get_owned(
            owner_session_hash=owner_session_hash,
            conversation_key=conversation_key,
        )
        await self._session.delete(conv)
        await self._session.flush()

    async def purge_expired(self, *, batch_size: int = 500) -> int:
        """Delete expired conversations in bounded batches (C6-12)."""
        safe_batch = max(1, min(batch_size, 5000))
        now = datetime.now(UTC)
        expired_ids = (
            select(AssistantConversation.id)
            .where(AssistantConversation.expires_at <= now)
            .limit(safe_batch)
        )
        result = await self._session.execute(
            delete(AssistantConversation).where(AssistantConversation.id.in_(expired_ids))
        )
        return int(result.rowcount or 0)
