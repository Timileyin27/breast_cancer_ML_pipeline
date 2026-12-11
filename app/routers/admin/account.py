"""The signed-in user's account page."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.dependencies import require_user
from app.models.users import User
from app.templating import templates

router = APIRouter(
    prefix="/admin/account",
    tags=["Admin: Account"],
    dependencies=[Depends(require_user)],
)


@router.get("", response_class=HTMLResponse, include_in_schema=False)
def view_account(
    request: Request, current_user: User = Depends(require_user)
) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "admin/account.html", {"current_user": current_user}
    )
