"""Schemy profilu a nakupnych nastaveni (kontrakt Fazy 2). Bez business logiky okrem validacie."""
from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from app.db.models.shopping_settings import PurchaseMode

# Riadiace znaky okrem noveho riadku (\n); zahrna aj \r, \t, \x00 a DEL.
_CONTROL_RE = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]")
_ANY_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_COUNTRY_RE = re.compile(r"[A-Z]{2}")
_MAX_STORES_LIST = 20


def _require_str(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("Hodnota musí byť text.")
    return value


def _single_line(value: Any) -> str:
    text = _require_str(value).strip()
    if _ANY_CONTROL_RE.search(text):
        raise ValueError("Text nesmie obsahovať riadiace znaky.")
    return text


def _decimal_from_input(value: Any) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("Hodnota musí byť desatinný reťazec.")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, (str, int)):
        try:
            dec = Decimal(str(value).strip())
        except InvalidOperation as exc:
            raise ValueError("Neplatné desatinné číslo.") from exc
    else:
        raise ValueError("Hodnota musí byť desatinný reťazec.")
    if not dec.is_finite():
        raise ValueError("Neplatné desatinné číslo.")
    if dec < 0:
        raise ValueError("Hodnota nesmie byť záporná.")
    if dec.as_tuple().exponent < -2:  # type: ignore[operator]
        raise ValueError("Najviac 2 desatinné miesta.")
    if dec >= Decimal("100000000"):
        raise ValueError("Hodnota je príliš veľká.")
    return dec.quantize(Decimal("0.01"))


def _check_store_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        raise ValueError("Hodnota musí byť zoznam.")
    if len(value) > _MAX_STORES_LIST:
        raise ValueError(f"Najviac {_MAX_STORES_LIST} položiek.")
    out: list[str] = []
    seen: set[str] = set()
    for item in value:
        text = _single_line(item)
        if not 1 <= len(text) <= 64:
            raise ValueError("Každá položka musí mať 1 až 64 znakov.")
        key = text.casefold()
        if key in seen:
            raise ValueError("Zoznam obsahuje duplicity.")
        seen.add(key)
        out.append(text)
    return out


def stores_overlap(preferred: list[str], excluded: list[str]) -> bool:
    return bool({s.casefold() for s in preferred} & {s.casefold() for s in excluded})


def _check_avatar_url(value: Any) -> str:
    text = _single_line(value)
    if not text or len(text) > 512:
        raise ValueError("URL musí mať 1 až 512 znakov.")
    try:
        parts = urlsplit(text)
    except ValueError as exc:
        raise ValueError("Neplatná URL.") from exc
    if parts.scheme not in ("http", "https") or not parts.hostname or " " in text:
        raise ValueError("Povolená je iba http alebo https URL.")
    return text


def _check_notes(value: Any) -> str | None:
    if value is None:
        return None
    text = _require_str(value).strip()
    if _CONTROL_RE.search(text):
        raise ValueError("Text nesmie obsahovať riadiace znaky.")
    if len(text) > 500:
        raise ValueError("Najviac 500 znakov.")
    return text or None


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    display_name: str
    avatar_url: str | None
    updated_at: datetime


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = None
    avatar_url: str | None = None

    @model_validator(mode="after")
    def _at_least_one(self) -> "ProfileUpdate":
        if not self.model_fields_set:
            raise ValueError("Telo musí obsahovať aspoň jedno pole.")
        if "display_name" in self.model_fields_set and self.display_name is None:
            raise ValueError("display_name nesmie byť null.")
        return self

    @field_validator("display_name", mode="before")
    @classmethod
    def _display_name(cls, v: Any) -> Any:
        if v is None:
            return None
        text = _single_line(v)
        if not 1 <= len(text) <= 128:
            raise ValueError("display_name musí mať 1 až 128 znakov.")
        return text

    @field_validator("avatar_url", mode="before")
    @classmethod
    def _avatar(cls, v: Any) -> Any:
        return None if v is None else _check_avatar_url(v)


class ShoppingSettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    street: str
    city: str
    district: str
    postal_code: str | None
    country_code: str
    latitude: float | None
    longitude: float | None
    delivery_notes: str | None
    purchase_mode: PurchaseMode
    search_radius_km: float
    preferred_stores: list[str]
    excluded_stores: list[str]
    max_stores: int
    min_net_saving_for_extra_store: Decimal
    include_delivery_fee: bool
    include_minimum_order_cost: bool
    include_travel_cost: bool
    updated_at: datetime | None

    @field_serializer("min_net_saving_for_extra_store")
    def _ser_money(self, v: Decimal) -> str:
        return format(v.quantize(Decimal("0.01")), "f")


class ShoppingSettingsUpdate(BaseModel):
    """Vstup PATCH. Ziadne profile_id/user_id/latitude/longitude/updated_at (extra=forbid)."""

    model_config = ConfigDict(extra="forbid")

    street: str | None = Field(default=None)
    city: str | None = None
    district: str | None = None
    postal_code: str | None = None
    country_code: str | None = None
    delivery_notes: str | None = None
    purchase_mode: PurchaseMode | None = None
    search_radius_km: float | None = Field(default=None, ge=0.5, le=50, allow_inf_nan=False)
    preferred_stores: list[str] | None = None
    excluded_stores: list[str] | None = None
    max_stores: int | None = Field(default=None, ge=1, le=3)
    min_net_saving_for_extra_store: Decimal | None = None
    include_delivery_fee: bool | None = None
    include_minimum_order_cost: bool | None = None
    include_travel_cost: bool | None = None

    _NULLABLE = frozenset({"postal_code", "delivery_notes"})

    @model_validator(mode="after")
    def _check_body(self) -> "ShoppingSettingsUpdate":
        if not self.model_fields_set:
            raise ValueError("Telo musí obsahovať aspoň jedno pole.")
        for name in self.model_fields_set:
            if name not in self._NULLABLE and getattr(self, name) is None:
                raise ValueError(f"{name} nesmie byť null.")
        if (
            self.preferred_stores is not None
            and self.excluded_stores is not None
            and stores_overlap(self.preferred_stores, self.excluded_stores)
        ):
            raise ValueError("Zoznamy preferovaných a vylúčených obchodov sa nesmú prekrývať.")
        return self

    @field_validator("street", "city", "district", mode="before")
    @classmethod
    def _addr_part(cls, v: Any) -> Any:
        if v is None:
            return None
        text = _single_line(v)
        if len(text) > 128:
            raise ValueError("Najviac 128 znakov.")
        return text

    @field_validator("postal_code", mode="before")
    @classmethod
    def _postal(cls, v: Any) -> Any:
        if v is None:
            return None
        text = _single_line(v)
        if len(text) > 16:
            raise ValueError("Najviac 16 znakov.")
        return text or None

    @field_validator("country_code", mode="before")
    @classmethod
    def _country(cls, v: Any) -> Any:
        if v is None:
            return None
        if not _COUNTRY_RE.fullmatch(_require_str(v)):
            raise ValueError("Kód krajiny musí mať dve veľké písmená.")
        return v

    @field_validator("delivery_notes", mode="before")
    @classmethod
    def _notes(cls, v: Any) -> Any:
        return _check_notes(v)

    @field_validator("preferred_stores", "excluded_stores", mode="before")
    @classmethod
    def _stores(cls, v: Any) -> Any:
        return None if v is None else _check_store_list(v)

    @field_validator("min_net_saving_for_extra_store", mode="before")
    @classmethod
    def _saving(cls, v: Any) -> Any:
        return None if v is None else _decimal_from_input(v)
