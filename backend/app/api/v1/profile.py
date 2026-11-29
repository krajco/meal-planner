"""Router /profile: validacia, volanie sluzby, mapovanie chyb. Bez business logiky.

Vlastnik dat sa vzdy odvodzuje zo session (`get_current_user`); klient neposiela
profile_id ani user_id. Telo poziadavky ani adresa sa nelogujú.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, no_store, require_same_origin
from app.core.exceptions import AppError
from app.schemas.profile import (
    ProfileOut,
    ProfileUpdate,
    ShoppingSettingsOut,
    ShoppingSettingsUpdate,
)
from app.services.auth_service import CurrentUser
from app.services.errors import NotFound, ValidationFailed
from app.services.profile_service import ProfileService

router = APIRouter(
    prefix="/profile",
    tags=["profile"],
    dependencies=[Depends(require_same_origin), Depends(no_store)],
)


def get_profile_service(db: Session = Depends(get_db)) -> ProfileService:
    return ProfileService(db)


@router.get("", response_model=ProfileOut)
def read_profile(
    current: CurrentUser = Depends(get_current_user),
    service: ProfileService = Depends(get_profile_service),
) -> ProfileOut:
    try:
        return service.get_profile(current.user_id)
    except NotFound as exc:
        raise AppError(exc.message, code="not_found", status_code=404) from None


@router.patch("", response_model=ProfileOut)
def update_profile(
    body: ProfileUpdate,
    current: CurrentUser = Depends(get_current_user),
    service: ProfileService = Depends(get_profile_service),
) -> ProfileOut:
    try:
        return service.update_profile(current.user_id, body)
    except NotFound as exc:
        raise AppError(exc.message, code="not_found", status_code=404) from None
    except ValidationFailed as exc:
        raise AppError(exc.message, code="validation_error", status_code=422) from None


@router.get("/shopping-settings", response_model=ShoppingSettingsOut)
def read_shopping_settings(
    current: CurrentUser = Depends(get_current_user),
    service: ProfileService = Depends(get_profile_service),
) -> ShoppingSettingsOut:
    try:
        return service.get_shopping_settings(current.user_id)
    except NotFound as exc:
        raise AppError(exc.message, code="not_found", status_code=404) from None


@router.patch("/shopping-settings", response_model=ShoppingSettingsOut)
def update_shopping_settings(
    body: ShoppingSettingsUpdate,
    current: CurrentUser = Depends(get_current_user),
    service: ProfileService = Depends(get_profile_service),
) -> ShoppingSettingsOut:
    try:
        return service.update_shopping_settings(current.user_id, body)
    except NotFound as exc:
        raise AppError(exc.message, code="not_found", status_code=404) from None
    except ValidationFailed as exc:
        raise AppError(exc.message, code="validation_error", status_code=422) from None
