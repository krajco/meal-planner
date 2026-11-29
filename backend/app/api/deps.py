"""Zavislosti API: nastavenia, DB, rate limiter, Origin kontrola, aktualny pouzivatel."""
from __future__ import annotations

from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.db.session import get_session
from app.services.auth_service import AuthService, CurrentUser
from app.services.login_rate_limiter import LoginRateLimiter

SAFE_ORIGIN_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
ORIGIN_ERROR_MESSAGE = "Požiadavka z tohto zdroja nie je povolená."
NOT_AUTHENTICATED_MESSAGE = "Nie ste prihlásený."


def settings_dep() -> Settings:
    return get_settings()


def get_db():
    """Preexport `get_session` (jedno miesto, ktore testy prepisuju)."""
    yield from get_session()


def get_login_rate_limiter(
    request: Request, settings: Settings = Depends(settings_dep)
) -> LoginRateLimiter:
    """Lazy instancia na aplikaciu (app.state), nie modulovy stav."""
    limiter = getattr(request.app.state, "login_rate_limiter", None)
    if limiter is None:
        limiter = LoginRateLimiter(
            max_attempts=settings.login_max_attempts,
            window_seconds=settings.login_window_seconds,
            lockout_seconds=settings.login_lockout_seconds,
        )
        request.app.state.login_rate_limiter = limiter
    return limiter


def get_auth_service(
    db: Session = Depends(get_db),
    settings: Settings = Depends(settings_dep),
    limiter: LoginRateLimiter = Depends(get_login_rate_limiter),
) -> AuthService:
    return AuthService(db, settings, limiter)


def get_client_ip(request: Request) -> str | None:
    """IP z pripojenia; X-Forwarded-For sa zamerne nedoveruje."""
    return request.client.host if request.client else None


def get_session_token(request: Request, settings: Settings = Depends(settings_dep)) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


def require_same_origin(request: Request, settings: Settings = Depends(settings_dep)) -> None:
    """Pri mutaciach vyzaduje platnu hlavicku Origin (CORS_ORIGINS, PUBLIC_BASE_URL alebo Host)."""
    if request.method.upper() in SAFE_ORIGIN_METHODS:
        return
    origin = (request.headers.get("origin") or "").strip().lower().rstrip("/")
    if origin and origin != "null":
        allowed = set(settings.allowed_origins)
        host = (request.headers.get("host") or "").strip().lower()
        if host:
            allowed.add(f"{request.url.scheme.lower()}://{host}")
        if origin in allowed:
            return
    raise AppError(ORIGIN_ERROR_MESSAGE, code="origin_not_allowed", status_code=403)


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def get_current_user(
    token: str | None = Depends(get_session_token),
    service: AuthService = Depends(get_auth_service),
) -> CurrentUser:
    user = service.authenticate_token(token)
    if user is None:
        raise AppError(NOT_AUTHENTICATED_MESSAGE, code="not_authenticated", status_code=401)
    return user
