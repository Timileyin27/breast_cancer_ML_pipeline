"""The site root: send people to their account or to sign up."""

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import RedirectResponse

from app.dependencies import get_current_user
from app.models.users import User

router = APIRouter(tags=["Public"])


@router.get("/", include_in_schema=False)
def home(
    request: Request, current_user: User | None = Depends(get_current_user)
) -> RedirectResponse:
    target = "view_account" if current_user else "sign_up_form"
    return RedirectResponse(
        str(request.url_for(target)), status_code=status.HTTP_303_SEE_OTHER
    )
