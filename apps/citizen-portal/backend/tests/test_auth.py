"""Comprehensive Phase B tests for authentication, Argon2id, opaque sessions, CSRF, and rate limiting."""

import logging
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from shared.schemas.common import ErrorEnvelope
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import hash_password, hash_session_token, verify_password
from app.db.session import get_db_session
from app.main import create_app
from app.models.portal import User, UserSession

_STRONG_PROD_SECRET = "A9x!mQ4#vP7@zL2$nR8^wT3&yF6*cH1k"


class InMemoryAuthDB:
    """Minimal async SQLAlchemy session double honoring CITEXT email uniqueness and rollback."""

    def __init__(self) -> None:
        self.users: dict[uuid.UUID, User] = {}
        self.sessions: dict[uuid.UUID, UserSession] = {}
        self._pending: list[object] = []

    def add(self, obj: object) -> None:
        self._pending.append(obj)

    async def commit(self) -> None:
        new_users: list[User] = []
        new_sessions: list[UserSession] = []
        for obj in self._pending:
            if isinstance(obj, User):
                if obj.id is None:
                    obj.id = uuid.uuid4()
                existing_emails = {
                    str(u.email).lower() for u in self.users.values() if u.id != obj.id
                }
                existing_emails.update(str(u.email).lower() for u in new_users)
                if str(obj.email).lower() in existing_emails:
                    self._pending.clear()
                    raise IntegrityError("INSERT INTO users", {}, Exception("duplicate email"))
                new_users.append(obj)
            elif isinstance(obj, UserSession):
                if obj.id is None:
                    obj.id = uuid.uuid4()
                new_sessions.append(obj)
        for u in new_users:
            self.users[u.id] = u
        for s in new_sessions:
            self.sessions[s.id] = s
        self._pending.clear()

    async def rollback(self) -> None:
        self._pending.clear()

    async def refresh(self, _obj: object) -> None:
        return None

    async def execute(self, stmt):
        compiled = str(stmt)
        params = stmt.compile().params

        class Result:
            def __init__(self, row=None):
                self._row = row

            def scalar_one_or_none(self):
                return self._row

            def first(self):
                return self._row

        # Query 1: select(UserSession, User).join(User, ...).where(UserSession.token_hash == ...)
        if "JOIN users" in compiled:
            token_hash = next(v for k, v in params.items() if "token_hash" in k)
            for s in self.sessions.values():
                if s.token_hash == token_hash:
                    u = self.users.get(s.user_id)
                    if u is not None:
                        return Result((s, u))
            return Result(None)

        # Query 2: select(User).where(User.email == ...)
        if "FROM users" in compiled:
            email_val = next(v for k, v in params.items() if "email" in k)
            for u in self.users.values():
                if str(u.email).lower() == str(email_val).lower():
                    return Result(u)
            return Result(None)

        # Query 3: select(UserSession).where(UserSession.token_hash == ...)
        if "FROM user_sessions" in compiled:
            token_hash = next(v for k, v in params.items() if "token_hash" in k)
            for s in self.sessions.values():
                if s.token_hash == token_hash and s.revoked_at is None:
                    return Result(s)
            return Result(None)

        return Result(None)


def _make_test_app(db: InMemoryAuthDB, **settings_overrides) -> tuple[TestClient, Settings]:
    rate_limiter.reset()
    defaults = {
        "portal_env": "test",
        "portal_session_secret": _STRONG_PROD_SECRET,
        "portal_allowed_origins": "http://127.0.0.1:3000",
        "portal_cookie_secure": False,
        "portal_auth_rate_limit_max": 10,
        "portal_auth_rate_limit_window_seconds": 60,
    }
    defaults.update(settings_overrides)
    settings = Settings(**defaults)
    app = create_app()

    async def override_db():
        yield db

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app), settings


def test_register_success_normalization_and_argon2id_storage() -> None:
    db = InMemoryAuthDB()
    client, _ = _make_test_app(db)

    raw_password = "SafeStudent!2026"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "  Student@Example.EDU ",
            "password": raw_password,
            "preferred_language": "gu",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "student@example.edu"
    assert body["preferred_language"] == "gu"
    assert "password" not in body
    assert "password_hash" not in body
    assert resp.headers["cache-control"] == "no-store"

    stored_user = next(iter(db.users.values()))
    assert stored_user.password_hash != raw_password
    assert stored_user.password_hash.startswith("$argon2id$")
    assert verify_password(stored_user.password_hash, raw_password) is True
    assert verify_password(stored_user.password_hash, "WrongPassword!2026") is False


def test_register_rejects_invalid_email_weak_password_and_duplicate() -> None:
    db = InMemoryAuthDB()
    client, _ = _make_test_app(db)

    assert (
        client.post(
            "/api/v1/auth/register", json={"email": "bad-email", "password": "SafePassword!1"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/auth/register", json={"email": "a@example.edu", "password": "short1!"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/auth/register", json={"email": "a@example.edu", "password": "onlylettersonly"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/auth/register", json={"email": "a@example.edu", "password": "          "}
        ).status_code
        == 422
    )

    first = client.post(
        "/api/v1/auth/register", json={"email": "dup@example.edu", "password": "SafePassword!1"}
    )
    assert first.status_code == 201

    dup = client.post(
        "/api/v1/auth/register", json={"email": "DUP@EXAMPLE.EDU", "password": "SafePassword!1"}
    )
    assert dup.status_code == 409
    env = ErrorEnvelope.model_validate(dup.json())
    assert env.error.code == "EMAIL_ALREADY_EXISTS"


def test_login_generic_errors_cookie_flags_and_no_secret_leak(
    caplog: pytest.LogCaptureFixture,
) -> None:
    db = InMemoryAuthDB()
    client, settings = _make_test_app(db)

    raw_password = "MyLoginSecret!99"
    client.post(
        "/api/v1/auth/register", json={"email": "login@example.edu", "password": raw_password}
    )

    unknown = client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.edu", "password": raw_password}
    )
    wrong = client.post(
        "/api/v1/auth/login", json={"email": "login@example.edu", "password": "WrongPassword!99"}
    )
    assert unknown.status_code == 401
    assert wrong.status_code == 401
    assert unknown.json()["error"]["message"] == wrong.json()["error"]["message"]
    assert unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"

    with caplog.at_level(logging.INFO):
        ok = client.post(
            "/api/v1/auth/login", json={"email": "LOGIN@example.edu", "password": raw_password}
        )
    assert ok.status_code == 200
    body = ok.json()
    assert body["user"]["email"] == "login@example.edu"
    assert "password_hash" not in str(body)
    assert "csrf_token" in body and len(body["csrf_token"]) >= 32

    set_cookie = ok.headers["set-cookie"]
    assert "cb_portal_session=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie
    assert "Path=/" in set_cookie
    assert "Max-Age=" in set_cookie

    raw_cookie_val = ok.cookies.get("cb_portal_session")
    assert raw_cookie_val is not None
    assert raw_cookie_val not in str(body)
    assert raw_password not in caplog.text
    assert raw_cookie_val not in caplog.text
    assert body["csrf_token"] not in caplog.text

    stored_session = next(iter(db.sessions.values()))
    assert stored_session.token_hash != raw_cookie_val
    assert stored_session.token_hash == hash_session_token(
        raw_cookie_val, settings.portal_session_secret
    )
    assert stored_session.csrf_token_hash != body["csrf_token"]


def test_production_login_sets_secure_cookie() -> None:
    db = InMemoryAuthDB()
    client, _ = _make_test_app(
        db,
        portal_env="production",
        portal_cookie_secure=True,
        portal_session_secret=_STRONG_PROD_SECRET,
    )
    client.post(
        "/api/v1/auth/register", json={"email": "prod@example.edu", "password": "ProdPassword!2026"}
    )
    login = client.post(
        "/api/v1/auth/login", json={"email": "prod@example.edu", "password": "ProdPassword!2026"}
    )
    assert login.status_code == 200
    assert "Secure" in login.headers["set-cookie"]


def test_session_me_csrf_rotation_logout_and_revocation() -> None:
    db = InMemoryAuthDB()
    client, _ = _make_test_app(db)

    assert client.get("/api/v1/auth/me").status_code == 401

    client.post(
        "/api/v1/auth/register", json={"email": "sess@example.edu", "password": "SessionPass!2026"}
    )
    login = client.post(
        "/api/v1/auth/login", json={"email": "sess@example.edu", "password": "SessionPass!2026"}
    )
    raw_cookie = login.cookies.get("cb_portal_session")
    csrf = login.json()["csrf_token"]
    assert raw_cookie

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "sess@example.edu"
    assert "password_hash" not in me.json()
    assert "csrf_token" not in me.json()

    # Logout without CSRF fails with 403.
    bad_logout = client.post("/api/v1/auth/logout")
    assert bad_logout.status_code == 403
    assert bad_logout.json()["error"]["code"] == "CSRF_INVALID"

    # Cross-origin logout fails with 403 even with valid CSRF.
    bad_origin = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf, "Origin": "https://evil.example"},
    )
    assert bad_origin.status_code == 403

    # Rotate CSRF token and confirm old token is invalidated.
    rotated_csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    assert rotated_csrf != csrf
    stale_csrf_logout = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert stale_csrf_logout.status_code == 403

    # Valid logout revokes session and clears cookie.
    logout = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": rotated_csrf, "Origin": "http://127.0.0.1:3000"},
    )
    assert logout.status_code == 204
    assert "Max-Age=0" in logout.headers["set-cookie"]

    # Reusing revoked raw cookie must be rejected.
    client.cookies.set("cb_portal_session", raw_cookie)
    reused = client.get("/api/v1/auth/me")
    assert reused.status_code == 401
    assert reused.json()["error"]["code"] == "SESSION_REVOKED"


def test_expired_session_rejected_and_session_fixation_prevented() -> None:
    db = InMemoryAuthDB()
    client, settings = _make_test_app(db)

    client.post(
        "/api/v1/auth/register", json={"email": "fix@example.edu", "password": "FixationPass!2026"}
    )
    first = client.post(
        "/api/v1/auth/login", json={"email": "fix@example.edu", "password": "FixationPass!2026"}
    )
    old_cookie = first.cookies.get("cb_portal_session")
    assert old_cookie

    # Logging in again while carrying old_cookie revokes old session and issues a new cookie.
    second = client.post(
        "/api/v1/auth/login", json={"email": "fix@example.edu", "password": "FixationPass!2026"}
    )
    new_cookie = second.cookies.get("cb_portal_session")
    assert new_cookie and new_cookie != old_cookie

    old_hash = hash_session_token(old_cookie, settings.portal_session_secret)
    new_hash = hash_session_token(new_cookie, settings.portal_session_secret)
    sessions_by_hash = {s.token_hash: s for s in db.sessions.values()}
    assert sessions_by_hash[old_hash].revoked_at is not None
    assert sessions_by_hash[new_hash].revoked_at is None

    # Clear jar first so httpx does not keep testserver.local cookie alongside domain="".
    client.cookies.clear()
    client.cookies.set("cb_portal_session", old_cookie)
    revoked = client.get("/api/v1/auth/me")
    assert revoked.status_code == 401
    assert revoked.json()["error"]["code"] == "SESSION_REVOKED"

    # Expire the new session and confirm SESSION_EXPIRED.
    sessions_by_hash[new_hash].expires_at = datetime.now(UTC) - timedelta(seconds=5)
    client.cookies.clear()
    client.cookies.set("cb_portal_session", new_cookie)
    expired = client.get("/api/v1/auth/me")
    assert expired.status_code == 401
    assert expired.json()["error"]["code"] == "SESSION_EXPIRED"


def test_auth_origin_sec_fetch_site_and_rate_limiting() -> None:
    db = InMemoryAuthDB()
    client, _ = _make_test_app(
        db, portal_auth_rate_limit_max=2, portal_auth_rate_limit_window_seconds=60
    )

    cross_site = client.post(
        "/api/v1/auth/login",
        json={"email": "x@example.edu", "password": "Password!1234"},
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert cross_site.status_code == 403

    bad_origin = client.post(
        "/api/v1/auth/register",
        json={"email": "x@example.edu", "password": "Password!1234"},
        headers={"Origin": "https://attacker.example"},
    )
    assert bad_origin.status_code == 403

    assert (
        client.post(
            "/api/v1/auth/login", json={"email": "x@example.edu", "password": "Password!1234"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login", json={"email": "x@example.edu", "password": "Password!1234"}
        ).status_code
        == 401
    )
    limited = client.post(
        "/api/v1/auth/login", json={"email": "x@example.edu", "password": "Password!1234"}
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMITED"
    assert int(limited.headers["retry-after"]) >= 1


def test_argon2id_hash_helper_direct() -> None:
    pw = "CivicBridge#2026"
    digest = hash_password(pw)
    assert digest.startswith("$argon2id$")
    assert verify_password(digest, pw) is True
    assert verify_password(digest, "wrong") is False
