"""Testy schem profilu. Adresy su neutralne."""
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.profile import (
    ProfileUpdate,
    ShoppingSettingsOut,
    ShoppingSettingsUpdate,
)


def upd(**kw):
    return ShoppingSettingsUpdate(**kw)


def test_empty_bodies_fail():
    with pytest.raises(ValidationError):
        ProfileUpdate()
    with pytest.raises(ValidationError):
        upd()


@pytest.mark.parametrize(
    "field", ["latitude", "longitude", "profile_id", "user_id", "updated_at", "bogus"]
)
def test_forbidden_fields_settings(field):
    with pytest.raises(ValidationError):
        upd(street="Ulica 1", **{field: 1})


@pytest.mark.parametrize("field", ["profile_id", "user_id", "bogus"])
def test_forbidden_fields_profile(field):
    with pytest.raises(ValidationError):
        ProfileUpdate(display_name="A", **{field: 1})


@pytest.mark.parametrize("v,ok", [(0, False), (1, True), (3, True), (4, False)])
def test_max_stores_bounds(v, ok):
    if ok:
        assert upd(max_stores=v).max_stores == v
    else:
        with pytest.raises(ValidationError):
            upd(max_stores=v)


@pytest.mark.parametrize("v,ok", [(0.4, False), (0.5, True), (50, True), (51, False)])
def test_radius_bounds(v, ok):
    if ok:
        upd(search_radius_km=v)
    else:
        with pytest.raises(ValidationError):
            upd(search_radius_km=v)


@pytest.mark.parametrize("v", ["-1", "2.001", "abc", "NaN", "Infinity", 2.5, True, None])
def test_min_saving_invalid(v):
    with pytest.raises(ValidationError):
        upd(min_net_saving_for_extra_store=v)


def test_min_saving_valid_and_serialized():
    u = upd(min_net_saving_for_extra_store="2.5")
    assert u.min_net_saving_for_extra_store == Decimal("2.50")
    assert isinstance(u.min_net_saving_for_extra_store, Decimal)
    out = ShoppingSettingsOut(
        street="", city="", district="", postal_code=None, country_code="SK",
        latitude=None, longitude=None, delivery_notes=None, purchase_mode="delivery",
        search_radius_km=5, preferred_stores=[], excluded_stores=[], max_stores=3,
        min_net_saving_for_extra_store=Decimal("2.5"), include_delivery_fee=True,
        include_minimum_order_cost=True, include_travel_cost=False, updated_at=None,
    )
    assert out.model_dump(mode="json")["min_net_saving_for_extra_store"] == "2.50"


def test_purchase_mode_enum():
    assert upd(purchase_mode="pickup").purchase_mode.value == "pickup"
    with pytest.raises(ValidationError):
        upd(purchase_mode="teleport")


def test_store_lists():
    assert upd(preferred_stores=[" Tesco ", "Lidl"]).preferred_stores == ["Tesco", "Lidl"]
    with pytest.raises(ValidationError):
        upd(preferred_stores=["Tesco", "tesco"])
    with pytest.raises(ValidationError):
        upd(preferred_stores=["A"], excluded_stores=["a"])
    with pytest.raises(ValidationError):
        upd(preferred_stores=[" "])
    with pytest.raises(ValidationError):
        upd(preferred_stores=["x" * 65])
    with pytest.raises(ValidationError):
        upd(preferred_stores=[f"s{i}" for i in range(21)])
    upd(preferred_stores=[f"s{i}" for i in range(20)])


def test_country_and_postal_and_address_limits():
    assert upd(country_code="CZ").country_code == "CZ"
    for bad in ("sk", "SKK", "S", "SK\n", ""):
        with pytest.raises(ValidationError):
            upd(country_code=bad)
    assert upd(postal_code="  ").postal_code is None
    assert upd(postal_code=None).postal_code is None
    with pytest.raises(ValidationError):
        upd(postal_code="1" * 17)
    assert upd(street="x" * 128).street == "x" * 128
    with pytest.raises(ValidationError):
        upd(street="x" * 129)
    assert upd(street="  Ulica 1 ").street == "Ulica 1"
    with pytest.raises(ValidationError):
        upd(city=None)


def test_delivery_notes():
    assert upd(delivery_notes="a" * 500).delivery_notes == "a" * 500
    with pytest.raises(ValidationError):
        upd(delivery_notes="a" * 501)
    assert upd(delivery_notes="  text  ").delivery_notes == "text"
    assert upd(delivery_notes="").delivery_notes is None
    assert upd(delivery_notes="   ").delivery_notes is None
    assert upd(delivery_notes=None).delivery_notes is None
    assert upd(delivery_notes="a\nb").delivery_notes == "a\nb"
    for bad in ("a\x00b", "a\tb", "a\rb", "a\x7fb"):
        with pytest.raises(ValidationError):
            upd(delivery_notes=bad)
    assert upd(delivery_notes=None).model_fields_set == {"delivery_notes"}


def test_profile_update_rules():
    assert ProfileUpdate(display_name="  Jana ").display_name == "Jana"
    for bad in ("", "  ", "x" * 129):
        with pytest.raises(ValidationError):
            ProfileUpdate(display_name=bad)
    with pytest.raises(ValidationError):
        ProfileUpdate(display_name=None)
    assert ProfileUpdate(avatar_url=None).avatar_url is None
    assert ProfileUpdate(avatar_url="https://example.com/a.png").avatar_url
    for bad in ("javascript:alert(1)", "ftp://example.com/a", "data:text/plain,x",
                "https://", "https://example.com/" + "a" * 512):
        with pytest.raises(ValidationError):
            ProfileUpdate(avatar_url=bad)
