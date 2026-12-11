"""Error handlers: browsers get a styled page, /api/ paths get JSON."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse, RedirectResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.dependencies import LoginRequired
from app.templating import templates

logger = logging.getLogger(__name__)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(LoginRequired)
    def redirect_to_sign_in(request: Request, exc: LoginRequired) -> Response:
        sign_in_url = request.url_for("sign_in_form").include_query_params(
            next=str(exc)
        )
        return RedirectResponse(str(sign_in_url), status_code=status.HTTP_303_SEE_OTHER)

    @app.exception_handler(StarletteHTTPException)
    def http_error(request: Request, exc: StarletteHTTPException) -> Response:
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
        template = "errors/404.html" if exc.status_code == 404 else "errors/error.html"
        return templates.TemplateResponse(
            request,
            template,
            {"status_code": exc.status_code, "detail": exc.detail},
            status_code=exc.status_code,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    def unhandled_error(request: Request, exc: Exception) -> Response:
        logger.exception("Unhandled error on %s", request.url.path)
        return templates.TemplateResponse(
            request,
            "errors/500.html",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
