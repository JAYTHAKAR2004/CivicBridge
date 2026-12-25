"""Tests for Citizen Portal database URL normalization and readiness diagnostics."""

from __future__ import annotations

import asyncio
import logging

import pytest

from app.db import session as db_session


def test_prepare_async_engine_args_normalizes_neon_url_and_preserves_tls() -> None:
    raw = (
        "postgresql://civicbridge_portal_app:SuperSecret99!"
        "@ep-example.ap-southeast-1.aws.neon.tech/civicbridge_portal_db"
        "?sslmode=require&channel_binding=require"
    )
    url, connect_args = db_session._prepare_async_engine_args(raw)

    assert url.drivername == "postgresql+asyncpg"
    assert url.database == "civicbridge_portal_db"
    assert url.username == "civicbridge_portal_app"
    assert "sslmode" not in url.query
    assert "channel_binding" not in url.query
    assert connect_args["ssl"] == "require"


def test_prepare_async_engine_args_preserves_explicit_ssl_query_and_sqlite() -> None:
    raw_pg = (
        "postgresql+asyncpg://civicbridge_portal_app:Pass123"
        "@ep-example.ap-southeast-1.aws.neon.tech/civicbridge_portal_db?ssl=require"
    )
    url_pg, args_pg = db_session._prepare_async_engine_args(raw_pg)
    assert url_pg.drivername == "postgresql+asyncpg"
    assert url_pg.query.get("ssl") == "require"
    assert args_pg == {}

    url_sq, args_sq = db_session._prepare_async_engine_args("sqlite+aiosqlite:///:memory:")
    assert url_sq.drivername == "sqlite+aiosqlite"
    assert args_sq == {}


def test_safe_database_error_redacts_urls_and_passwords() -> None:
    exc = RuntimeError(
        "Failed connecting to postgresql+asyncpg://civicbridge_portal_app:TopSecretPW@ep-1.neon.tech/civicbridge_portal_db?ssl=require "
        "with password=AnotherSecretValue"
    )
    sanitized = db_session._safe_database_error(exc)

    assert "TopSecretPW" not in sanitized
    assert "AnotherSecretValue" not in sanitized
    assert "ep-1.neon.tech" not in sanitized
    assert "[REDACTED_DB_URL]" in sanitized
    assert "[REDACTED]" in sanitized


def test_check_database_ready_logs_sanitized_failure_and_timeout(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    class _FailingEngine:
        def connect(self):
            raise TimeoutError(
                "Timed out connecting to postgresql://civicbridge_portal_app:LeakedPW@ep-1.neon.tech/civicbridge_portal_db"
            )

    monkeypatch.setattr(db_session, "get_engine", lambda: _FailingEngine())

    with caplog.at_level(logging.WARNING, logger="app.db.session"):
        ok, detail = asyncio.run(db_session.check_database_ready())

    assert ok is False
    assert detail == "TimeoutError"
    assert len(caplog.records) == 1
    extra_data = caplog.records[0].extra_data  # type: ignore[attr-defined]
    assert extra_data["exception_type"] == "TimeoutError"
    assert extra_data["timed_out"] is True
    assert extra_data["timeout_seconds"] == db_session.READINESS_TIMEOUT_SECONDS
    assert "LeakedPW" not in extra_data["error"]
    assert "ep-1.neon.tech" not in extra_data["error"]
