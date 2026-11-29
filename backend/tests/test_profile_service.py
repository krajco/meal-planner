"""Testy ProfileService. Adresy su neutralne."""
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.db.models.profile import Profile
from app.db.models.shopping_settings import PurchaseMode, ShoppingSettings
from app.db.models.user import User, UserRole

from app.schemas.profile import ProfileUpdate, ShoppingSettingsUpdate
from app.services.errors import NotFound, ValidationFailed
from app.services.profile_service import ProfileService


@pytest.fixture
def users(session):
    ids = []
    for name in ("patrik", "partnerka"):
        u = User(username=name, password_hash="x", role=UserRole.USER, is_active=True)
        session.add(u)
        session.flush()
        session.add(Profile(user_id=u.id, display_name=name.capitalize()))
        ids.append(u.id)
    session.commit()
    return ids


@pytest.fixture
def svc(session):
    return ProfileService(session)


def count_rows(session):
    return session.scalar(select(func.count()).select_from(ShoppingSettings))


def test_unknown_user_not_found(svc):
    with pytest.raises(NotFound):
        svc.get_profile(999)
    with pytest.raises(NotFound):
        svc.update_profile(999, ProfileUpdate(display_name="A"))
    with pytest.raises(NotFound):
        svc.get_shopping_settings(999)
    with pytest.raises(NotFound):
        svc.update_shopping_settings(999, ShoppingSettingsUpdate(street="Ulica 1"))


def test_get_profile_and_update(svc, users):
    p = svc.get_profile(users[0])
    assert p.display_name == "Patrik" and p.avatar_url is None
    out = svc.update_profile(users[0], ProfileUpdate(avatar_url="https://example.com/a.png"))
    assert out.display_name == "Patrik"
    assert out.avatar_url == "https://example.com/a.png"
    out = svc.update_profile(users[0], ProfileUpdate(avatar_url=None))
    assert out.avatar_url is None
    assert svc.get_profile(users[1]).display_name == "Partnerka"


def test_get_settings_defaults_without_write(svc, session, users):
    s = svc.get_shopping_settings(users[0])
    assert (s.street, s.city, s.district) == ("", "", "")
    assert s.delivery_notes is None and s.updated_at is None
    assert s.latitude is None and s.longitude is None
    assert s.country_code == "SK" and s.purchase_mode == PurchaseMode.DELIVERY
    assert s.search_radius_km == 5 and s.max_stores == 3
    assert s.min_net_saving_for_extra_store == Decimal("2.00")
    assert (s.include_delivery_fee, s.include_minimum_order_cost, s.include_travel_cost) == (
        True, True, False)
    assert s.preferred_stores == [] and s.excluded_stores == []
    assert count_rows(session) == 0


def test_upsert_creates_row_and_partial_patch(svc, session, users):
    out = svc.update_shopping_settings(
        users[0], ShoppingSettingsUpdate(street="Ulica 1", city="Mesto")
    )
    assert count_rows(session) == 1
    assert out.street == "Ulica 1" and out.city == "Mesto" and out.district == ""
    assert out.updated_at is not None
    out2 = svc.update_shopping_settings(users[0], ShoppingSettingsUpdate(max_stores=2))
    assert out2.max_stores == 2 and out2.street == "Ulica 1" and out2.city == "Mesto"
    assert count_rows(session) == 1


def test_min_saving_roundtrip(svc, users):
    out = svc.update_shopping_settings(
        users[0], ShoppingSettingsUpdate(min_net_saving_for_extra_store="2.5")
    )
    assert out.min_net_saving_for_extra_store == Decimal("2.50")
    assert out.model_dump(mode="json")["min_net_saving_for_extra_store"] == "2.50"
    again = svc.get_shopping_settings(users[0])
    assert isinstance(again.min_net_saving_for_extra_store, Decimal)
    assert again.min_net_saving_for_extra_store == Decimal("2.50")


def test_delivery_notes_lifecycle(svc, users):
    out = svc.update_shopping_settings(
        users[0], ShoppingSettingsUpdate(delivery_notes="  Zvonček 2\nposchodie 3 ")
    )
    assert out.delivery_notes == "Zvonček 2\nposchodie 3"
    out = svc.update_shopping_settings(users[0], ShoppingSettingsUpdate(city="Mesto"))
    assert out.delivery_notes == "Zvonček 2\nposchodie 3"
    out = svc.update_shopping_settings(users[0], ShoppingSettingsUpdate(delivery_notes=None))
    assert out.delivery_notes is None
    svc.update_shopping_settings(users[0], ShoppingSettingsUpdate(delivery_notes="x"))
    out = svc.update_shopping_settings(users[0], ShoppingSettingsUpdate(delivery_notes="  "))
    assert out.delivery_notes is None


def test_overlap_checked_against_resulting_state(svc, session, users):
    svc.update_shopping_settings(
        users[0], ShoppingSettingsUpdate(preferred_stores=["Tesco"], excluded_stores=["Kaufland"])
    )
    with pytest.raises(ValidationFailed):
        svc.update_shopping_settings(users[0], ShoppingSettingsUpdate(excluded_stores=["tesco"]))
    with pytest.raises(ValidationFailed):
        svc.update_shopping_settings(users[0], ShoppingSettingsUpdate(preferred_stores=["KAUFLAND"]))
    session.rollback()
    out = svc.get_shopping_settings(users[0])
    assert out.preferred_stores == ["Tesco"] and out.excluded_stores == ["Kaufland"]


def test_users_isolated(svc, users):
    a, b = users
    svc.update_shopping_settings(
        a, ShoppingSettingsUpdate(street="Ulica 1", city="Mesto", delivery_notes="poznámka A")
    )
    svc.update_profile(a, ProfileUpdate(display_name="Zmenené"))
    sb = svc.get_shopping_settings(b)
    assert sb.street == "" and sb.delivery_notes is None and sb.updated_at is None
    assert svc.get_profile(b).display_name == "Partnerka"
    svc.update_shopping_settings(b, ShoppingSettingsUpdate(street="Ulica 2", delivery_notes=None))
    sa = svc.get_shopping_settings(a)
    assert sa.street == "Ulica 1" and sa.delivery_notes == "poznámka A"
    assert svc.get_shopping_settings(b).street == "Ulica 2"


def test_no_profile_id_parameter():
    import inspect

    for name in ("get_profile", "update_profile", "get_shopping_settings",
                 "update_shopping_settings"):
        params = inspect.signature(getattr(ProfileService, name)).parameters
        assert "profile_id" not in params and "user_id" in params


def test_service_does_not_log_values(svc, users, caplog):
    import logging

    with caplog.at_level(logging.DEBUG):
        svc.update_shopping_settings(
            users[0], ShoppingSettingsUpdate(street="Ulica 1", delivery_notes="tajne")
        )
    assert "Ulica 1" not in caplog.text and "tajne" not in caplog.text
