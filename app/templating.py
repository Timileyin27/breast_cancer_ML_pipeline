"""The single Jinja2 environment. Routers and the email module import it."""

from datetime import datetime
from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.security import get_csrf_token

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=TEMPLATES_DIR)  # autoescape is on for .html


# --------------------------------------------------------------------------
# Flash messages
# --------------------------------------------------------------------------
FLASH_KEY = "_flashes"


def flash(request: Request, message: str, category: str = "info") -> None:
    """Queue a one-time message for the next page. Category matches a Bootstrap
    alert colour: success, info, warning, danger."""
    request.session.setdefault(FLASH_KEY, []).append(
        {"message": message, "category": category}
    )


def get_flashed_messages(request: Request) -> list[dict[str, str]]:
    return request.session.pop(FLASH_KEY, [])


# --------------------------------------------------------------------------
# Filters
# --------------------------------------------------------------------------
def format_datetime(value: datetime | None, fmt: str = "%d %b %Y, %H:%M") -> str:
    return value.strftime(fmt) if value else ""


templates.env.filters["datetime"] = format_datetime
templates.env.globals["app_name"] = settings.app_name
templates.env.globals["get_flashed_messages"] = get_flashed_messages
templates.env.globals["csrf_token"] = get_csrf_token
