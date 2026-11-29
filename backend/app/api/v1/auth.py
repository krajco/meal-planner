"""Router /auth: validacia, volanie sluzby, mapovanie chyb, cookie. Bez business logiky."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse

from app.api.deps import (
    get_auth_service,
    get_client_ip,
    get_current_user,
    get_session_token,
    no_store,
    require_same_origin,
    settings_dep,
)
from app.api.session_cookie import clear_session_cookie, set_session_cookie
from app.core.config import Settings
from app.core.exceptions import AppError
from app.schemas.auth import LoginRequest, MeResponse
from app.services.auth_service import AuthService, CurrentUser
from app.services.errors import AuthenticationFailed, RateLimited

INVALID_CREDENTIALS_MESSAGE = "Nesprávne používateľské meno alebo heslo."
TOO_MANY_ATTEMPTS_MESSAGE = "Príliš veľa pokusov. Skúste to neskôr."

router = APIRouter(
    prefix="/auth", tags=["auth"], dependencies=[Depends(require_same_origin), Depends(no_store)]
)


@router.post("/login", response_model=MeResponse)
def login(
    body: LoginRequest,
    response: Response,
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(settings_dep),
    client_ip: str | None = Depends(get_client_ip),
    current_token: str | None = Depends(get_session_token),
):
    try:
        issued = service.login(body.username, body.password, client_ip, current_token)
    except AuthenticationFailed:
        raise AppError(
            INVALID_CREDENTIALS_MESSAGE, code="invalid_credentials", status_code=401
        ) from None
    except RateLimited as exc:
        return JSONResponse(
            status_code=429,
            content={"error": {"code": "too_many_attempts", "message": TOO_MANY_ATTEMPTS_MESSAGE}},
            headers={
                "Retry-After": str(exc.retry_after_seconds),
                "Cache-Control": "no-store",
            },
        )
    set_session_cookie(response, issued.token, settings)
    return MeResponse(
        username=issued.user.username,
        role=issued.user.role.value,
        display_name=issued.display_name,
    )


@router.post("/logout", status_code=204, response_class=Response)
def logout(
    response: Response,
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(settings_dep),
    token: str | None = Depends(get_session_token),
) -> None:
    service.logout(token)
    clear_session_cookie(response, settings)


@router.get("/me", response_model=MeResponse)
def me(current: CurrentUser = Depends(get_current_user)) -> MeResponse:
    return MeResponse(
        username=current.username, role=current.role, display_name=current.display_name
    )
