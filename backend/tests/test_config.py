import os
import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import SECRET_KEY_PLACEHOLDER, Settings
from tests.conftest import PROJECT_ROOT

ENV_EXAMPLE = PROJECT_ROOT / ".env.example"
EXPECTED_VARS = {
    "DATABASE_URL", "APP_ENV", "SECRET_KEY", "SESSION_COOKIE_SECURE", "CORS_ORIGINS",
    "DATA_DIR", "XML_DATA_DIR", "AI_PROVIDER", "AI_API_KEY", "WOLT_AUTOMATION_ENABLED",
    "PLAYWRIGHT_HEADLESS", "PUBLIC_BASE_URL", "PORT",
}


def _parse_env_example() -> dict[str, str]:
    values = {}
    for line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip()
    return values


@pytest.fixture
def clean_env(monkeypatch):
    for name in EXPECTED_VARS:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_defaults(clean_env):
    s = Settings(_env_file=None)
    assert s.database_url == f"sqlite:///{(PROJECT_ROOT / 'data' / 'meal_planner.db').as_posix()}"
    assert s.app_env == "local"
    assert s.secret_key == SECRET_KEY_PLACEHOLDER
    assert s.session_cookie_secure is False
    assert s.cors_origins_list == ["http://localhost:5173"]
    assert s.data_dir == "./data"
    assert s.xml_data_dir == "./data/xml"
    assert s.ai_provider == "none"
    assert s.ai_api_key == ""
    assert s.wolt_automation_enabled is False
    assert s.playwright_headless is True
    assert s.public_base_url == ""
    assert s.port == 8000


def test_env_example_has_all_13_variables():
    values = _parse_env_example()
    assert len(values) == 13
    assert set(values) == EXPECTED_VARS


def test_env_example_ai_api_key_is_empty():
    assert _parse_env_example()["AI_API_KEY"] == ""


def test_env_example_has_no_real_looking_secrets():
    values = _parse_env_example()
    assert values["SECRET_KEY"] == SECRET_KEY_PLACEHOLDER
    assert not re.search(r"sk-[A-Za-z0-9]{10,}", ENV_EXAMPLE.read_text(encoding="utf-8"))


def test_production_with_placeholder_secret_fails(clean_env):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", secret_key="")


def test_production_with_real_secret_ok(clean_env):
    s = Settings(_env_file=None, app_env="production", secret_key="x" * 40)
    assert s.app_env == "production"


def test_non_production_allows_placeholder(clean_env):
    assert Settings(_env_file=None, app_env="test").secret_key == SECRET_KEY_PLACEHOLDER


def test_port_from_environment(clean_env):
    clean_env.setenv("PORT", "9123")
    assert Settings(_env_file=None).port == 9123


def test_cors_origins_list_parsing(clean_env):
    clean_env.setenv("CORS_ORIGINS", "http://a.test, http://b.test ,")
    assert Settings(_env_file=None).cors_origins_list == ["http://a.test", "http://b.test"]


def test_ai_api_key_not_in_repr(clean_env):
    s = Settings(_env_file=None, ai_api_key="super-secret-value")
    assert "super-secret-value" not in repr(s)


def test_default_database_path_independent_of_cwd(clean_env, tmp_path):
    clean_env.chdir(tmp_path)
    url = Settings(_env_file=None).database_url
    path = url.removeprefix("sqlite:///")
    assert Path(path).is_absolute()
    assert Path(path) == (PROJECT_ROOT / "data" / "meal_planner.db")


def test_default_database_path_follows_data_dir(clean_env, tmp_path):
    clean_env.setenv("DATA_DIR", str(tmp_path / "d"))
    url = Settings(_env_file=None).database_url
    assert url == f"sqlite:///{(tmp_path / 'd' / 'meal_planner.db').as_posix()}"


def test_explicit_database_url_is_kept(clean_env):
    clean_env.setenv("DATABASE_URL", "sqlite:///./x.db")
    assert Settings(_env_file=None).database_url == "sqlite:///./x.db"
