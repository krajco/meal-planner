from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.shopping_settings import ShoppingSettings


class ShoppingSettingsRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_profile_id(self, profile_id: int) -> ShoppingSettings | None:
        return self._session.scalar(
            select(ShoppingSettings).where(ShoppingSettings.profile_id == profile_id)
        )

    def add(self, settings: ShoppingSettings) -> ShoppingSettings:
        self._session.add(settings)
        self._session.flush()
        return settings
