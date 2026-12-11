"""Form schemas for sign-up and code sign-in.

Validators raise plain-English messages because they are shown on the page.
"""

import re

from email_validator import EmailNotValidError, validate_email
from pydantic import BaseModel, ConfigDict, field_validator

from app.security import SIGN_IN_CODE_LENGTH

USERNAME_MIN_LENGTH = 3
USERNAME_MAX_LENGTH = 50
# Letters, digits, dot, dash and underscore: safe in URLs and easy to read aloud.
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+$")
CODE_PATTERN = re.compile(rf"^\d{{{SIGN_IN_CODE_LENGTH}}}$")


class _EmailForm(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: str

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        try:
            result = validate_email(value, check_deliverability=False)
        except EmailNotValidError as exc:
            raise ValueError("Enter a valid email address.") from exc
        # Stored lower-cased so Ada@Example.com and ada@example.com are one account.
        return result.normalized.lower()


class SignUpForm(_EmailForm):
    username: str

    @field_validator("username")
    @classmethod
    def _valid_username(cls, value: str) -> str:
        if not USERNAME_MIN_LENGTH <= len(value) <= USERNAME_MAX_LENGTH:
            raise ValueError(
                f"Username must be {USERNAME_MIN_LENGTH} to "
                f"{USERNAME_MAX_LENGTH} characters."
            )
        if not USERNAME_PATTERN.match(value):
            raise ValueError("Use only letters, numbers, dots, dashes and underscores.")
        return value


class SignInForm(_EmailForm):
    pass


class VerifyCodeForm(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    code: str

    @field_validator("code")
    @classmethod
    def _six_digits(cls, value: str) -> str:
        if not CODE_PATTERN.match(value):
            raise ValueError(
                f"Enter the {SIGN_IN_CODE_LENGTH}-digit code from your email."
            )
        return value
