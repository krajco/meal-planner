from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.db.models.user_session import UserSession


class SessionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, user_session: UserSession) -> UserSession:
        self._session.add(user_session)
        self._session.flush()
        return user_session

    def get_active_by_token_hash(self, token_hash: str, now: datetime) -> UserSession | None:
        stmt = (
            select(UserSession)
            .options(joinedload(UserSession.user))
            .where(UserSession.token_hash == token_hash, UserSession.expires_at > now)
        )
        return self._session.scalar(stmt)

    def delete_by_token_hash(self, token_hash: str) -> int:
        result = self._session.execute(
            delete(UserSession).where(UserSession.token_hash == token_hash)
        )
        return result.rowcount or 0

    def delete_expired_for_user(self, user_id: int, now: datetime) -> int:
        result = self._session.execute(
            delete(UserSession).where(
                UserSession.user_id == user_id, UserSession.expires_at <= now
            )
        )
        return result.rowcount or 0
