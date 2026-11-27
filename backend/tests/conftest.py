"""Fixtury testov. Vsetko I/O ide do tmp adresarov, nikdy do repozitara."""
import os
import tempfile
from pathlib import Path

# Import app.db.session vytvara engine z predvoleneho DATABASE_URL (a adresar pre SQLite).
# Preto pred akymkolvek importom aplikacie smerujeme prostredie do docasneho adresara.
_BOOT_DIR = Path(tempfile.mkdtemp(prefix="meal_planner_tests_"))
os.environ["DATABASE_URL"] = f"sqlite:///{_BOOT_DIR / 'boot.db'}"
os.environ["APP_ENV"] = "test"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.api.deps import settings_dep  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import build_engine  # noqa: E402
from app.main import create_app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent


@pytest.fixture(autouse=True)
def _clean_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def db_url(tmp_path) -> str:
    return f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def settings(db_url, tmp_path) -> Settings:
    # _env_file=None: nikdy necitat realny .env
    return Settings(
        _env_file=None,
        database_url=db_url,
        app_env="test",
        data_dir=str(tmp_path / "data"),
        xml_data_dir=str(tmp_path / "data" / "xml"),
    )


@pytest.fixture
def engine(db_url):
    eng = build_engine(db_url)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def session(engine):
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as s:
        yield s


@pytest.fixture
def client(settings):
    app = create_app()
    app.dependency_overrides[settings_dep] = lambda: settings
    with TestClient(app) as c:
        yield c
