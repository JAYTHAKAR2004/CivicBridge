"""Focused security hardening tests for Scholarship Services config, middleware, and logging."""

import json
import logging
import sys
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.core.config import Settings, _DEFAULT_DEV_SESSION_SECRET
from app.core.logging import REDACTED, JsonLogFormatter, request_id_ctx
from app.core.middleware import MAX_REQUEST_ID_LENGTH, resolve_request_id
from app.main import create_app


_STRONG_PROD_SECRET = "S7p!kM4#vQ9@rL2$wX6^zT8&cF5*nH1b"


def _make_exception_record(message: str, exc: Exception) -> logging.LogRecord:
    try:
        raise exc
    except type(exc):
        return logging.LogRecord(
            name="app.test",
            level=logging.ERROR,
            pathname=__file__,
            lineno=1,
            msg=message,
            args=(),
            exc_info=sys.exc_info(),
        )


def test_production_rejects_default_and_weak_secrets_without_leaking_values() -> None:
    with pytest.raises(ValidationError) as exc_default:
        Settings(
            scholarships_env="production",
            scholarships_cookie_secure=True,
        )
    assert _DEFAULT_DEV_SESSION_SECRET not in str(exc_default.value)

    weak_secrets = (
        "replace_with_long_random_session_secret",
        "too-short-mixed-123!",
        "a" * 40,
        "0123456789" * 4,
        f" {_STRONG_PROD_SECRET} ",
    )
    for weak in weak_secrets:
        with pytest.raises(ValidationError) as exc_info:
            Settings(
                scholarships_env="production",
                scholarships_session_secret=weak,
                scholarships_cookie_secure=True,
            )
        error_text = str(exc_info.value)
        assert weak not in error_text
        assert weak.strip() not in error_text
        for err in exc_info.value.errors(include_input=False):
            assert "input" not in err
            assert weak not in repr(err)
            assert weak.strip() not in repr(err)


def test_production_enforces_secure_cookie_and_accepts_strong_config() -> None:
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            scholarships_env="production",
            scholarships_session_secret=_STRONG_PROD_SECRET,
            scholarships_cookie_secure=False,
        )
    assert "SCHOLARSHIPS_COOKIE_SECURE" in str(exc_info.value)
    assert _STRONG_PROD_SECRET not in str(exc_info.value)

    valid = Settings(
        scholarships_env="production",
        scholarships_session_secret=_STRONG_PROD_SECRET,
        scholarships_cookie_secure=True,
        scholarships_embedding_api_key="sk-embed-secret-value-123456",
        scholarships_admin_auth_config="admin-secret-config",
    )
    assert valid.is_production is True
    assert valid.scholarships_cookie_secure is True
    rendered = repr(valid)
    assert _STRONG_PROD_SECRET not in rendered
    assert "sk-embed-secret-value-123456" not in rendered
    assert "admin-secret-config" not in rendered


def test_development_defaults_remain_unchanged() -> None:
    dev = Settings(scholarships_env="development")
    assert dev.scholarships_session_secret == _DEFAULT_DEV_SESSION_SECRET
    assert dev.scholarships_cookie_secure is False
    assert dev.scholarships_env == "development"


def test_resolve_request_id_valid_missing_unsafe_and_oversized() -> None:
    assert resolve_request_id("svc-123_ABC.45:67") == "svc-123_ABC.45:67"
    assert resolve_request_id("a" * MAX_REQUEST_ID_LENGTH) == "a" * MAX_REQUEST_ID_LENGTH

    invalid_values = (
        None,
        "",
        "   ",
        "req\r\ninjected: true",
        "req with spaces",
        'req"quote\\slash',
        "<script>alert(1)</script>",
        "a" * (MAX_REQUEST_ID_LENGTH + 1),
    )
    for bad in invalid_values:
        resolved = resolve_request_id(bad)
        assert resolved.startswith("req_")
        assert len(resolved) == 36
        if bad:
            assert resolved != bad


def test_middleware_request_id_response_and_log_consistency(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = TestClient(create_app())

    valid_id = "trace_scholar-01.ab:99"
    token_seen: list[str] = []

    class CaptureRequestIdFilter(logging.Filter):
        def filter(self, record: logging.LogRecord) -> bool:
            token_seen.append(request_id_ctx.get())
            return True

    access_logger = logging.getLogger("app.access")
    flt = CaptureRequestIdFilter()
    access_logger.addFilter(flt)
    try:
        with caplog.at_level(logging.INFO, logger="app.access"):
            ok_resp = client.get("/health", headers={"X-Request-ID": valid_id})
        assert ok_resp.status_code == 200
        assert ok_resp.headers["X-Request-ID"] == valid_id
        assert token_seen == [valid_id]

        token_seen.clear()
        caplog.clear()
        unsafe_id = "bad;<script>\t" + ("x" * 100)
        with caplog.at_level(logging.INFO, logger="app.access"):
            bad_resp = client.get("/health", headers={"X-Request-ID": unsafe_id})
        assert bad_resp.status_code == 200
        assigned = bad_resp.headers["X-Request-ID"]
        assert assigned.startswith("req_")
        assert assigned != unsafe_id
        assert token_seen == [assigned]
        assert unsafe_id not in caplog.text
    finally:
        access_logger.removeFilter(flt)


def test_json_log_formatter_suppresses_exception_details_in_production_and_staging() -> None:
    secret_token = "sk-supersecret1234567890abcdef"
    raw_detail = f"Database leaked {secret_token} for user@example.edu"
    record = _make_exception_record("Request failed", RuntimeError(raw_detail))
    record.exc_text = f"preformatted traceback {secret_token}"

    token = request_id_ctx.set("req_corr_999")
    try:
        prod_output = JsonLogFormatter(service_name="scholarship-services-backend", env="production").format(record)
        staging_output = JsonLogFormatter(service_name="scholarship-services-backend", env="staging").format(record)
    finally:
        request_id_ctx.reset(token)

    for output in (prod_output, staging_output):
        parsed = json.loads(output)
        assert parsed["request_id"] == "req_corr_999"
        assert parsed["exception_type"] == "RuntimeError"
        assert "exception" not in parsed
        assert raw_detail not in output
        assert secret_token not in output
        assert "user@example.edu" not in output
        assert "Traceback" not in output
        assert "preformatted traceback" not in output


def test_json_log_formatter_keeps_redacted_traceback_in_development() -> None:
    secret_token = "sk-supersecret1234567890abcdef"
    record = _make_exception_record("Request failed", ValueError(f"boom {secret_token}"))

    token = request_id_ctx.set("req_dev_789")
    try:
        dev_output = JsonLogFormatter(service_name="scholarship-services-backend", env="development").format(record)
    finally:
        request_id_ctx.reset(token)

    parsed = json.loads(dev_output)
    assert parsed["request_id"] == "req_dev_789"
    assert "exception" in parsed
    assert "ValueError" in parsed["exception"]
    assert "Traceback" in parsed["exception"]
    assert REDACTED in parsed["exception"]
    assert secret_token not in dev_output


def test_explicit_env_overrides_os_getenv_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    record = _make_exception_record("Boom", RuntimeError("sensitive internal detail"))

    # Explicit production overrides SCHOLARSHIPS_ENV=development.
    monkeypatch.setenv("SCHOLARSHIPS_ENV", "development")
    prod_out = JsonLogFormatter(service_name="scholarship-services-backend", env="production").format(record)
    prod_parsed = json.loads(prod_out)
    assert prod_parsed["exception_type"] == "RuntimeError"
    assert "exception" not in prod_parsed
    assert "sensitive internal detail" not in prod_out

    # Explicit development overrides SCHOLARSHIPS_ENV=production.
    monkeypatch.setenv("SCHOLARSHIPS_ENV", "production")
    dev_out = JsonLogFormatter(service_name="scholarship-services-backend", env="development").format(record)
    dev_parsed = json.loads(dev_out)
    assert "exception" in dev_parsed
    assert "Traceback" in dev_parsed["exception"]


def test_create_app_passes_explicit_scholarships_logging_settings() -> None:
    fake_settings = Settings(
        scholarships_env="production",
        scholarships_log_level="WARNING",
        scholarships_session_secret=_STRONG_PROD_SECRET,
        scholarships_cookie_secure=True,
    )
    with (
        patch("app.main.get_settings", return_value=fake_settings),
        patch("app.main.configure_logging") as mock_configure,
    ):
        create_app()

    mock_configure.assert_called_once_with(
        service_name="scholarship-services-backend",
        level="WARNING",
        env="production",
    )


def test_api_docs_disabled_in_production_and_enabled_in_development() -> None:
    prod_settings = Settings(
        scholarships_env="production",
        scholarships_session_secret=_STRONG_PROD_SECRET,
        scholarships_cookie_secure=True,
    )
    with patch("app.main.get_settings", return_value=prod_settings):
        prod_client = TestClient(create_app())
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert prod_client.get(path).status_code == 404

    dev_settings = Settings(scholarships_env="development")
    with patch("app.main.get_settings", return_value=dev_settings):
        dev_client = TestClient(create_app())
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert dev_client.get(path).status_code == 200
