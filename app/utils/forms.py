"""Turn raw form fields into a validated schema or a field -> message dict."""

from typing import TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


def validate_form(schema: type[T], data: dict) -> tuple[T | None, dict[str, str]]:
    """Return (model, {}) on success, or (None, {field: message}) for the form."""
    try:
        return schema.model_validate(data), {}
    except ValidationError as exc:
        errors: dict[str, str] = {}
        for err in exc.errors():
            field = str(err["loc"][0]) if err["loc"] else "form"
            # First message per field; drop Pydantic's "Value error, " prefix.
            errors.setdefault(field, err["msg"].removeprefix("Value error, "))
        return None, errors
