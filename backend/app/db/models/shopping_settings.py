from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Enum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from app.db.base import Base, UtcDateTime, utcnow

if TYPE_CHECKING:
    from app.db.models.profile import Profile

_CENTS = Decimal("0.01")


class PurchaseMode(str, enum.Enum):
    DELIVERY = "delivery"
    PICKUP = "pickup"
    BOTH = "both"


class Money2(TypeDecorator):
    """Numeric(10, 2) s Decimal bez straty presnosti aj v SQLite (bez float).

    Aplikacia pracuje vzdy s Decimal (float sa odmieta). SQLite nema natívny Decimal, preto
    ovladac ulozi hodnotu s najviac 2 desatinnymi miestami a po nacitani sa vzdy znovu
    prevedie na Decimal s 2 miestami (pre rozsah Numeric(10, 2) bez straty).
    """

    impl = Numeric(10, 2)
    cache_ok = True

    def process_bind_param(self, value: Any, dialect):
        if value is None:
            return None
        if isinstance(value, float):
            raise TypeError("float nie je povoleny, pouzi Decimal alebo str.")
        dec = value if isinstance(value, Decimal) else Decimal(str(value))
        dec = dec.quantize(_CENTS)
        return dec

    def process_result_value(self, value: Any, dialect):
        if value is None:
            return None
        return Decimal(str(value)).quantize(_CENTS)


class ShoppingSettings(Base):
    __tablename__ = "shopping_settings"
    __table_args__ = (
        CheckConstraint("search_radius_km > 0", name="search_radius_positive"),
        CheckConstraint("max_stores >= 1", name="max_stores_min"),
    )

    profile_id: Mapped[int] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True, autoincrement=False
    )
    # Prazdny retazec = nevyplnene. Cislo domu je sucastou `street`.
    street: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    city: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    district: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    postal_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    country_code: Mapped[str] = mapped_column(String(2), default="SK", nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    delivery_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    purchase_mode: Mapped[PurchaseMode] = mapped_column(
        Enum(
            PurchaseMode,
            name="purchase_mode",
            native_enum=False,
            length=16,
            create_constraint=True,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=PurchaseMode.DELIVERY,
        nullable=False,
    )
    search_radius_km: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    preferred_stores: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    excluded_stores: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    max_stores: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    min_net_saving_for_extra_store: Mapped[Decimal] = mapped_column(
        Money2, default=Decimal("2.00"), nullable=False
    )
    include_delivery_fee: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    include_minimum_order_cost: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    include_travel_cost: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=utcnow, onupdate=utcnow, nullable=False
    )

    profile: Mapped["Profile"] = relationship()
