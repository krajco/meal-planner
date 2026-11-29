from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.profile import Profile


class ProfileRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_user_id(self, user_id: int) -> Profile | None:
        return self._session.scalar(select(Profile).where(Profile.user_id == user_id))

    def add(self, profile: Profile) -> Profile:
        self._session.add(profile)
        self._session.flush()
        return profile
