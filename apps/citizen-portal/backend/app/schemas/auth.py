"""Pydantic v2 request and response schemas for Citizen Portal authentication."""

import re
import uuid

from pydantic import Field, field_validator

from shared.common.enums import Language
from shared.schemas.common import StrictBaseModel

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128


def normalize_email(raw_email: str) -> str:
    return raw_email.strip().lower()


def _validate_email_value(value: str) -> str:
    normalized = normalize_email(value)
    if len(normalized) > 254 or not _EMAIL_PATTERN.fullmatch(normalized):
        raise ValueError("Enter a valid email address.")
    return normalized


class RegisterRequest(StrictBaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH, repr=False)
    preferred_language: Language = Language.EN

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _validate_email_value(value)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Password cannot be whitespace only.")
        has_letter = any(ch.isalpha() for ch in value)
        has_digit_or_symbol = any(not ch.isalpha() and not ch.isspace() for ch in value)
        if not (has_letter and has_digit_or_symbol):
            raise ValueError("Password must include letters and at least one number or symbol.")
        return value


class LoginRequest(StrictBaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH, repr=False)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _validate_email_value(value)


class UserPublic(StrictBaseModel):
    id: uuid.UUID
    email: str
    preferred_language: Language


class LoginResponse(StrictBaseModel):
    user: UserPublic
    csrf_token: str = Field(repr=False)


class CsrfTokenResponse(StrictBaseModel):
    csrf_token: str = Field(repr=False)
