"""Sluzba autentifikacie: login, overenie a zrusenie session, auditne logy. Bez FastAPI."""
from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    generate_session_token,
    hash_password,
    hash_session_token,
    password_needs_rehash,
    verify_dummy_password,
    verify_password,
)
from app.db.models.profile import Profile
from app.db.models.user import User
from app.db.models.user_session import UserSession
from app.repositories.profile_repository import ProfileRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.services.errors import AuthenticationFailed, RateLimited
from app.services.login_rate_limiter import LoginRateLimiter

audit_log = logging.getLogger("app.audit")

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f  ]")
_MAX_LOG_USERNAME = 64


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _safe_username(username: str) -> str:
    """Orezane a bez riadiacich znakov (ochrana pred log injection)."""
    return _CONTROL_CHARS.sub("", str(username))[:_MAX_LOG_USERNAME]


@dataclass(frozen=True)
class CurrentUser:
    user_id: int
    username: str
    role: str
    display_name: str


@dataclass(frozen=True)
class IssuedSession:
    """Surovy token je urceny iba pre router (cookie); nikdy sa neloguje."""

    token: str
    expires_at: datetime
    user: User
    profile: Profile | None
    display_name: str


class AuthService:
    def __init__(
        self,
        session: Session,
        settings: Settings,
        rate_limiter: LoginRateLimiter,
        clock: Callable[[], datetime] = _utcnow,
    ) -> None:
        self._db = session
        self._settings = settings
        self._limiter = rate_limiter
        self._clock = clock
        self._users = UserRepository(session)
        self._profiles = ProfileRepository(session)
        self._sessions = SessionRepository(session)

    def _audit(self, event: str, username: str, client_ip: str | None, **extra: str) -> None:
        audit_log.info(
            event,
            extra={
                "event": event,
                "username": _safe_username(username),
                "client_ip": _safe_username(client_ip or "unknown"),
                **extra,
            },
        )

    def login(
        self,
        username: str,
        password: str,
        client_ip: str | None,
        current_token: str | None = None,
    ) -> IssuedSession:
        user_key = LoginRateLimiter.user_key(username)
        ip_key = LoginRateLimiter.ip_key(client_ip)
        try:
            self._limiter.check(user_key, ip_key)
        except RateLimited:
            self._audit("login_failed", username, client_ip, reason="locked")
            raise

        user = self._users.get_by_username(username.strip().lower())
        if user is None or not user.is_active:
            verify_dummy_password(password)
            ok = False
        else:
            ok = verify_password(password, user.password_hash)

        if not ok or user is None:
            self._limiter.register_failure(user_key, ip_key)
            self._audit("login_failed", username, client_ip, reason="bad_credentials")
            raise AuthenticationFailed()

        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)

        self._limiter.register_success(user_key)

        now = self._clock()
        self._sessions.delete_expired_for_user(user.id, now)
        if current_token:
            self._sessions.delete_by_token_hash(hash_session_token(current_token))

        token = generate_session_token()
        expires_at = now + timedelta(hours=self._settings.session_ttl_hours)
        self._sessions.add(
            UserSession(
                user_id=user.id,
                token_hash=hash_session_token(token),
                created_at=now,
                expires_at=expires_at,
            )
        )
        profile = self._profiles.get_by_user_id(user.id)
        display_name = profile.display_name if profile else user.username
        self._db.commit()
        self._audit("login_success", user.username, client_ip)
        return IssuedSession(
            token=token,
            expires_at=expires_at,
            user=user,
            profile=profile,
            display_name=display_name,
        )

    def authenticate_token(self, token: str | None) -> CurrentUser | None:
        if not token:
            return None
        found = self._sessions.get_active_by_token_hash(hash_session_token(token), self._clock())
        if found is None or not found.user.is_active:
            return None
        user = found.user
        profile = self._profiles.get_by_user_id(user.id)
        return CurrentUser(
            user_id=user.id,
            username=user.username,
            role=user.role.value,
            display_name=profile.display_name if profile else user.username,
        )

    def logout(self, token: str | None) -> None:
        if not token:
            return
        token_hash = hash_session_token(token)
        found = self._sessions.get_active_by_token_hash(token_hash, self._clock())
        username = found.user.username if found is not None else ""
        removed = self._sessions.delete_by_token_hash(token_hash)
        self._db.commit()
        if removed:
            self._audit("logout", username, None)
