"""Password hashing (Argon2id), opaque token generation, and keyed SHA-256 hashing."""

import hashlib
import hmac
import secrets

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# OWASP Argon2id baseline parameters (64 MiB memory, 3 iterations, 4 lanes).
_PASSWORD_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

# Pre-computed dummy hash used to equalize timing when login email does not exist.
_DUMMY_PASSWORD_HASH: str = _PASSWORD_HASHER.hash("civicbridge-dummy-timing-guard-value")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _PASSWORD_HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a password against an Argon2id hash without raising on mismatch."""
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_dummy_password(password: str) -> None:
    """Run Argon2id verification against a dummy hash to mitigate user enumeration timing."""
    verify_password(_DUMMY_PASSWORD_HASH, password)


def needs_password_rehash(password_hash: str) -> bool:
    try:
        return _PASSWORD_HASHER.check_needs_rehash(password_hash)
    except InvalidHashError:
        return False


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a cryptographically secure URL-safe opaque token."""
    return secrets.token_urlsafe(nbytes)


def hash_session_token(raw_token: str, secret: str) -> str:
    """Compute keyed SHA-256 (HMAC-SHA256) hash for opaque session or CSRF tokens.

    Raw tokens are never stored in PostgreSQL or written to application logs.
    """
    return hmac.new(
        key=secret.encode("utf-8"),
        msg=raw_token.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).hexdigest()


def verify_token_hash(raw_token: str, expected_hash: str, secret: str) -> bool:
    """Constant-time verification of a raw token against its stored keyed SHA-256 hash."""
    computed = hash_session_token(raw_token, secret)
    return hmac.compare_digest(computed, expected_hash)


def summarize_user_agent(raw_user_agent: str | None) -> str | None:
    """Store only a truncated, control-character-free device label (no raw fingerprint)."""
    if not raw_user_agent:
        return None
    cleaned = "".join(ch for ch in raw_user_agent if ch.isprintable()).strip()
    return cleaned[:160] or None
