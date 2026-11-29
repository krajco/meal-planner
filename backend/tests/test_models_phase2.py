"""Testy modelov Faze 2. Adresy su vymyslene a neutralne."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.db.models import (
    Profile,
    PurchaseMode,
    ShoppingSettings,
    User,
    UserSession,
)
from app.repositories.profile_repository import ProfileRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.shopping_settings_repository import ShoppingSettingsRepository

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def _user(session, name="alice"):
    u = User(username=name, password_hash="hash-not-real")
    u.profile = Profile(display_name=name.title())
    session.add(u)
    session.commit()
    return u


def _sess(user_id, token_hash, expires_at=None):
    return UserSession(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at or NOW + timedelta(hours=1),
    )


def _settings(profile_id, **kw):
    return ShoppingSettings(profile_id=profile_id, street="Ulica 1", city="Mesto", district="Mestska cast", **kw)


# --- sessions ---------------------------------------------------------------

def test_session_has_no_raw_token_column(engine):
    cols = {c["name"] for c in inspect(engine).get_columns("sessions")}
    assert cols == {"id", "user_id", "token_hash", "created_at", "expires_at"}


def test_token_hash_unique(session):
    u = _user(session)
    session.add(_sess(u.id, "a" * 64))
    session.commit()
    session.add(_sess(u.id, "a" * 64))
    with pytest.raises(IntegrityError):
        session.commit()


def test_session_requires_existing_user(session):
    session.add(_sess(9999, "b" * 64))
    with pytest.raises(IntegrityError):
        session.commit()


def test_session_user_id_indexed(engine):
    idx = inspect(engine).get_indexes("sessions")
    assert any(i["column_names"] == ["user_id"] for i in idx)


def test_session_times_are_utc_aware(session):
    u = _user(session)
    s = _sess(u.id, "c" * 64)
    session.add(s)
    session.commit()
    session.expire_all()
    loaded = session.get(UserSession, s.id)
    assert loaded.expires_at.tzinfo is not None
    assert loaded.expires_at.utcoffset() == timedelta(0)
    assert loaded.created_at.utcoffset() == timedelta(0)


def test_deleting_user_deletes_sessions(session):
    u = _user(session)
    session.add(_sess(u.id, "d" * 64))
    session.commit()
    session.delete(u)
    session.commit()
    assert session.scalar(select(UserSession)) is None


def test_deleting_user_row_cascades_in_db(session):
    u = _user(session)
    session.add(_sess(u.id, "e" * 64))
    session.commit()
    session.execute(text("DELETE FROM users WHERE id = :i"), {"i": u.id})
    session.commit()
    assert session.scalar(select(UserSession)) is None


# --- shopping settings ------------------------------------------------------

def test_defaults(session):
    u = _user(session)
    session.add(_settings(u.profile.id))
    session.commit()
    session.expire_all()
    s = session.get(ShoppingSettings, u.profile.id)
    assert s.country_code == "SK"
    assert s.purchase_mode == PurchaseMode.DELIVERY
    assert s.search_radius_km == 5
    assert s.max_stores == 3
    assert s.min_net_saving_for_extra_store == Decimal("2.00")
    assert s.preferred_stores == [] and s.excluded_stores == []
    assert (s.include_delivery_fee, s.include_minimum_order_cost, s.include_travel_cost) == (
        True,
        True,
        False,
    )
    assert s.postal_code is None and s.latitude is None and s.longitude is None
    assert s.delivery_notes is None
    assert s.updated_at.utcoffset() == timedelta(0)


def test_profile_id_is_primary_key(session, engine):
    assert inspect(engine).get_pk_constraint("shopping_settings")["constrained_columns"] == [
        "profile_id"
    ]
    u = _user(session)
    session.add(_settings(u.profile.id))
    session.commit()
    session.expunge_all()
    session.add(_settings(u.profile.id))
    with pytest.raises(IntegrityError):
        session.commit()


def test_settings_requires_existing_profile(session):
    session.add(_settings(9999))
    with pytest.raises(IntegrityError):
        session.commit()


def test_decimal_roundtrip_exact(session):
    u = _user(session)
    session.add(_settings(u.profile.id, min_net_saving_for_extra_store=Decimal("2.50")))
    session.commit()
    session.expire_all()
    v = session.get(ShoppingSettings, u.profile.id).min_net_saving_for_extra_store
    assert isinstance(v, Decimal)
    assert v == Decimal("2.50") and str(v) == "2.50"


def test_decimal_rejects_float(session):
    u = _user(session)
    session.add(_settings(u.profile.id, min_net_saving_for_extra_store=2.5))
    with pytest.raises(Exception):
        session.commit()


def test_json_lists_roundtrip(session):
    u = _user(session)
    session.add(
        _settings(u.profile.id, preferred_stores=["A", "B"], excluded_stores=["C"])
    )
    session.commit()
    session.expire_all()
    s = session.get(ShoppingSettings, u.profile.id)
    assert s.preferred_stores == ["A", "B"] and s.excluded_stores == ["C"]


def test_purchase_mode_values_and_constraint(session):
    u = _user(session)
    session.add(_settings(u.profile.id, purchase_mode=PurchaseMode.BOTH))
    session.commit()
    raw = session.execute(text("SELECT purchase_mode FROM shopping_settings")).scalar_one()
    assert raw == "both"
    with pytest.raises(IntegrityError):
        session.execute(text("UPDATE shopping_settings SET purchase_mode = 'bogus'"))


@pytest.mark.parametrize("kw", [{"search_radius_km": 0}, {"search_radius_km": -1}, {"max_stores": 0}])
def test_check_constraints(session, kw):
    u = _user(session)
    session.add(_settings(u.profile.id, **kw))
    with pytest.raises(IntegrityError):
        session.commit()


def test_deleting_profile_deletes_settings(session):
    u = _user(session)
    session.add(_settings(u.profile.id))
    session.commit()
    session.delete(u)  # kaskada user -> profile -> settings (DB)
    session.commit()
    assert session.scalar(select(ShoppingSettings)) is None


def test_deleting_profile_row_cascades_in_db(session):
    u = _user(session)
    session.add(_settings(u.profile.id))
    session.commit()
    session.execute(text("DELETE FROM profiles WHERE id = :i"), {"i": u.profile.id})
    session.commit()
    assert session.scalar(select(ShoppingSettings)) is None


def test_updated_at_changes_on_update(session):
    u = _user(session)
    s = _settings(u.profile.id)
    session.add(s)
    session.commit()
    first = s.updated_at
    s.city = "Iné mesto"
    session.commit()
    assert s.updated_at > first


def test_delivery_notes_multiline_roundtrip_and_null(session):
    u = _user(session)
    notes = "Zvonit na 2. poschodie.\nVchod zozadu."
    s = _settings(u.profile.id, delivery_notes=notes)
    session.add(s)
    session.commit()
    session.expire_all()
    s = session.get(ShoppingSettings, u.profile.id)
    assert s.delivery_notes == notes
    s.delivery_notes = None
    session.commit()
    assert session.execute(text("SELECT delivery_notes FROM shopping_settings")).scalar_one() is None


# --- repozitare -------------------------------------------------------------

def test_session_repository_active_and_expired(session):
    u = _user(session)
    repo = SessionRepository(session)
    repo.add(_sess(u.id, "1" * 64, NOW + timedelta(minutes=5)))
    repo.add(_sess(u.id, "2" * 64, NOW - timedelta(minutes=5)))
    session.commit()
    active = repo.get_active_by_token_hash("1" * 64, NOW)
    assert active is not None and active.user.username == "alice"
    assert repo.get_active_by_token_hash("2" * 64, NOW) is None
    assert repo.get_active_by_token_hash("3" * 64, NOW) is None
    # presne v case expiracie uz neplati
    assert repo.get_active_by_token_hash("1" * 64, NOW + timedelta(minutes=5)) is None


def test_session_repository_deletes(session):
    a, b = _user(session, "alice"), _user(session, "bob")
    repo = SessionRepository(session)
    repo.add(_sess(a.id, "1" * 64, NOW + timedelta(hours=1)))
    repo.add(_sess(a.id, "2" * 64, NOW - timedelta(hours=1)))
    repo.add(_sess(b.id, "3" * 64, NOW - timedelta(hours=1)))
    session.commit()
    assert repo.delete_expired_for_user(a.id, NOW) == 1
    remaining = {s.token_hash for s in session.scalars(select(UserSession))}
    assert remaining == {"1" * 64, "3" * 64}  # cudzia expirovana ostala
    assert repo.delete_by_token_hash("1" * 64) == 1
    assert repo.delete_by_token_hash("1" * 64) == 0
    session.commit()


def test_profile_and_settings_repositories(session):
    u = _user(session)
    prepo = ProfileRepository(session)
    assert prepo.get_by_user_id(u.id).display_name == "Alice"
    assert prepo.get_by_user_id(9999) is None
    srepo = ShoppingSettingsRepository(session)
    assert srepo.get_by_profile_id(u.profile.id) is None
    srepo.add(_settings(u.profile.id))
    session.commit()
    assert srepo.get_by_profile_id(u.profile.id).city == "Mesto"
    other = Profile(user_id=_user(session, "bob").id, display_name="X")
    assert prepo.get_by_user_id(other.user_id).display_name == "Bob"
