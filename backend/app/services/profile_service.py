"""Sluzba profilu a nakupnych nastaveni vlastnika (kap. 5.1, 6.3, 9). Bez FastAPI.

Vlastnik sa vzdy urcuje z `user_id` dodaneho routerom zo session; sluzba nema `profile_id`
parameter. Hodnoty adresy a `delivery_notes` sa nelogujú.
"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from app.db.models.profile import Profile
from app.db.models.shopping_settings import PurchaseMode, ShoppingSettings
from app.repositories.profile_repository import ProfileRepository
from app.repositories.shopping_settings_repository import ShoppingSettingsRepository
from app.schemas.profile import (
    ProfileOut,
    ProfileUpdate,
    ShoppingSettingsOut,
    ShoppingSettingsUpdate,
    stores_overlap,
)
from app.services.errors import NotFound, ValidationFailed


def default_shopping_settings() -> ShoppingSettingsOut:
    """Neutralne vychodiská (predpoklad 10); nic sa nezapisuje."""
    return ShoppingSettingsOut(
        street="",
        city="",
        district="",
        postal_code=None,
        country_code="SK",
        latitude=None,
        longitude=None,
        delivery_notes=None,
        purchase_mode=PurchaseMode.DELIVERY,
        search_radius_km=5.0,
        preferred_stores=[],
        excluded_stores=[],
        max_stores=3,
        min_net_saving_for_extra_store=Decimal("2.00"),
        include_delivery_fee=True,
        include_minimum_order_cost=True,
        include_travel_cost=False,
        updated_at=None,
    )


class ProfileService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._profiles = ProfileRepository(session)
        self._settings = ShoppingSettingsRepository(session)

    def _profile(self, user_id: int) -> Profile:
        profile = self._profiles.get_by_user_id(user_id)
        if profile is None:
            raise NotFound("Profil sa nenašiel.")
        return profile

    def get_profile(self, user_id: int) -> ProfileOut:
        return ProfileOut.model_validate(self._profile(user_id))

    def update_profile(self, user_id: int, data: ProfileUpdate) -> ProfileOut:
        profile = self._profile(user_id)
        for name, value in data.model_dump(exclude_unset=True).items():
            setattr(profile, name, value)
        self._session.commit()
        self._session.refresh(profile)
        return ProfileOut.model_validate(profile)

    def get_shopping_settings(self, user_id: int) -> ShoppingSettingsOut:
        profile = self._profile(user_id)
        row = self._settings.get_by_profile_id(profile.id)
        if row is None:
            return default_shopping_settings()
        return ShoppingSettingsOut.model_validate(row)

    def update_shopping_settings(
        self, user_id: int, data: ShoppingSettingsUpdate
    ) -> ShoppingSettingsOut:
        profile = self._profile(user_id)
        changes = data.model_dump(exclude_unset=True)
        row = self._settings.get_by_profile_id(profile.id)
        base = (
            default_shopping_settings()
            if row is None
            else ShoppingSettingsOut.model_validate(row)
        )
        preferred = changes.get("preferred_stores", base.preferred_stores)
        excluded = changes.get("excluded_stores", base.excluded_stores)
        if stores_overlap(preferred, excluded):
            raise ValidationFailed(
                "Zoznamy preferovaných a vylúčených obchodov sa nesmú prekrývať."
            )
        if row is None:
            values = base.model_dump(exclude={"updated_at", "latitude", "longitude"})
            values.update(changes)
            row = ShoppingSettings(profile_id=profile.id, **values)
            self._settings.add(row)
        else:
            for name, value in changes.items():
                setattr(row, name, value)
        self._session.commit()
        self._session.refresh(row)
        return ShoppingSettingsOut.model_validate(row)
