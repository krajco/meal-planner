from datetime import timedelta, timezone

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.db.models.profile import Profile
from app.db.models.user import User, UserRole


def _user(name="alice"):
    return User(username=name, password_hash="hash-not-real")


def test_create_user_with_profile(session):
    u = _user()
    u.profile = Profile(display_name="Alice")
    session.add(u)
    session.commit()
    loaded = session.get(User, u.id)
    assert loaded.role == UserRole.USER
    assert loaded.is_active is True
    assert loaded.profile.display_name == "Alice"
    assert loaded.profile.user_id == u.id


def test_username_unique(session):
    session.add(_user("bob"))
    session.commit()
    session.add(_user("bob"))
    with pytest.raises(IntegrityError):
        session.commit()


def test_profile_user_id_unique(session):
    u = _user()
    session.add(u)
    session.commit()
    session.add(Profile(user_id=u.id, display_name="A"))
    session.commit()
    session.add(Profile(user_id=u.id, display_name="B"))
    with pytest.raises(IntegrityError):
        session.commit()


def test_profile_foreign_key_to_users_defined(engine):
    fks = inspect(engine).get_foreign_keys("profiles")
    assert len(fks) == 1
    assert fks[0]["referred_table"] == "users"
    assert fks[0]["constrained_columns"] == ["user_id"]


def test_profile_foreign_key_enforced(session):
    session.add(Profile(user_id=9999, display_name="orphan"))
    with pytest.raises(IntegrityError):
        session.commit()


def test_created_at_is_utc_aware(session):
    u = _user()
    session.add(u)
    session.commit()
    session.expire_all()
    loaded = session.get(User, u.id)
    assert loaded.created_at.tzinfo is not None
    assert loaded.created_at.utcoffset() == timedelta(0)
    assert loaded.updated_at.utcoffset() == timedelta(0)


def test_naive_datetime_rejected(session):
    from datetime import datetime

    u = _user()
    u.created_at = datetime(2024, 1, 1)
    session.add(u)
    with pytest.raises(Exception):
        session.commit()
    session.rollback()


def test_non_utc_datetime_normalised_to_utc(session):
    from datetime import datetime

    u = _user()
    u.created_at = datetime(2024, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=2)))
    session.add(u)
    session.commit()
    session.expire_all()
    got = session.get(User, u.id).created_at
    assert got.utcoffset() == timedelta(0)
    assert got.hour == 10
