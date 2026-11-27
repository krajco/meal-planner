from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from app.core.config import get_settings
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.session import build_engine
from tests.conftest import BACKEND_DIR


def _alembic_cfg() -> Config:
    return Config(str(BACKEND_DIR / "alembic.ini"))


def _use_db(monkeypatch, url):
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("APP_ENV", "test")
    get_settings.cache_clear()  # env.py cita URL cez get_settings()


def _tables(url):
    eng = build_engine(url)
    try:
        return set(inspect(eng).get_table_names())
    finally:
        eng.dispose()


def test_upgrade_head_creates_tables(monkeypatch, db_url):
    _use_db(monkeypatch, db_url)
    command.upgrade(_alembic_cfg(), "head")
    assert {"users", "profiles", "alembic_version"} <= _tables(db_url)


def test_downgrade_base_removes_tables(monkeypatch, db_url):
    _use_db(monkeypatch, db_url)
    cfg = _alembic_cfg()
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    assert not ({"users", "profiles"} & _tables(db_url))


def test_autogenerate_finds_no_differences(monkeypatch, db_url):
    _use_db(monkeypatch, db_url)
    command.upgrade(_alembic_cfg(), "head")
    eng = build_engine(db_url)
    try:
        with eng.connect() as conn:
            ctx = MigrationContext.configure(conn, opts={"compare_type": True})
            diff = compare_metadata(ctx, Base.metadata)
    finally:
        eng.dispose()
    assert diff == []
