from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Text, inspect, text

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.session import build_engine
from tests.test_migrations import _alembic_cfg, _tables, _use_db


def test_upgrade_creates_phase2_tables(monkeypatch, db_url):
    _use_db(monkeypatch, db_url)
    command.upgrade(_alembic_cfg(), "head")
    assert {"users", "profiles", "sessions", "shopping_settings"} <= _tables(db_url)


def test_delivery_notes_is_nullable_text(monkeypatch, db_url):
    _use_db(monkeypatch, db_url)
    command.upgrade(_alembic_cfg(), "head")
    eng = build_engine(db_url)
    try:
        col = {c["name"]: c for c in inspect(eng).get_columns("shopping_settings")}["delivery_notes"]
    finally:
        eng.dispose()
    assert isinstance(col["type"], Text)
    assert col["nullable"] is True
    assert col["default"] is None


def test_downgrade_to_0001_keeps_users_and_profiles(monkeypatch, db_url):
    _use_db(monkeypatch, db_url)
    cfg = _alembic_cfg()
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0001")
    tables = _tables(db_url)
    assert not ({"sessions", "shopping_settings"} & tables)
    assert {"users", "profiles"} <= tables
    command.downgrade(cfg, "base")
    assert not ({"users", "profiles"} & _tables(db_url))
    command.upgrade(cfg, "head")  # znova hore
    assert {"sessions", "shopping_settings"} <= _tables(db_url)


def test_no_diff_between_models_and_migration(monkeypatch, db_url):
    _use_db(monkeypatch, db_url)
    command.upgrade(_alembic_cfg(), "head")
    eng = build_engine(db_url)
    try:
        with eng.connect() as conn:
            ctx = MigrationContext.configure(conn, opts={"compare_type": True})
            assert compare_metadata(ctx, Base.metadata) == []
    finally:
        eng.dispose()


def test_migration_inserts_no_data(monkeypatch, db_url):
    _use_db(monkeypatch, db_url)
    command.upgrade(_alembic_cfg(), "head")
    eng = build_engine(db_url)
    try:
        with eng.connect() as conn:
            for t in ("users", "profiles", "sessions", "shopping_settings"):
                assert conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one() == 0
    finally:
        eng.dispose()
