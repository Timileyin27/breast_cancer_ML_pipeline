"""Application entry point: wiring only."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.errors import register_error_handlers
from app.routers import auth
from app.routers.admin import account
from app.routers.public import home

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title=settings.app_name)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret_key,
    https_only=settings.cookie_secure,
    same_site="lax",
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

for router in (home.router, auth.router, account.router):
    app.include_router(router)

register_error_handlers(app)


@app.get("/healthz", include_in_schema=False)
def health_check() -> dict[str, str]:
    return {"status": "alive"}
