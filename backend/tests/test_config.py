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
    "PLAYWRIGHT_HEADLESS", "PUBLIC_BASE_URL", "PORT", "SESSION_COOKIE_NAME",
    "SESSION_TTL_HOURS", "LOGIN_MAX_ATTEMPTS", "LOGIN_WINDOW_SECONDS",
    "LOGIN_LOCKOUT_SECONDS",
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
    assert s.session_cookie_name == "mp_session"
    assert s.session_ttl_hours == 168
    assert s.login_max_attempts == 5
    assert s.login_window_seconds == 900
    assert s.login_lockout_seconds == 900


def test_env_example_has_all_18_variables():
    values = _parse_env_example()
    assert len(values) == 18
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
    s = Settings(_env_file=None, app_env="production", secret_key="x" * 40, session_cookie_secure=True)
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


def test_env_example_values_match_defaults(clean_env):
    values = _parse_env_example()
    s = Settings(_env_file=None)
    assert values["SESSION_COOKIE_NAME"] == s.session_cookie_name
    assert int(values["SESSION_TTL_HOURS"]) == s.session_ttl_hours
    assert int(values["LOGIN_MAX_ATTEMPTS"]) == s.login_max_attempts
    assert int(values["LOGIN_WINDOW_SECONDS"]) == s.login_window_seconds
    assert int(values["LOGIN_LOCKOUT_SECONDS"]) == s.login_lockout_seconds


@pytest.mark.parametrize("field,value", [
    ("session_ttl_hours", 0),
    ("session_ttl_hours", 721),
    ("login_max_attempts", 0),
    ("login_max_attempts", -1),
    ("login_window_seconds", 0),
    ("login_lockout_seconds", -5),
    ("session_cookie_name", ""),
    ("session_cookie_name", "a b"),
    ("session_cookie_name", "a;b"),
])
def test_invalid_session_settings_fail(clean_env, field, value):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{field: value})


def test_session_ttl_bounds_ok(clean_env):
    assert Settings(_env_file=None, session_ttl_hours=1).session_ttl_hours == 1
    assert Settings(_env_file=None, session_ttl_hours=720).session_ttl_hours == 720


def test_session_settings_from_environment(clean_env):
    clean_env.setenv("SESSION_TTL_HOURS", "24")
    clean_env.setenv("SESSION_COOKIE_NAME", "sid")
    s = Settings(_env_file=None)
    assert s.session_ttl_hours == 24
    assert s.session_cookie_name == "sid"


def test_allowed_origins_default(clean_env):
    assert Settings(_env_file=None).allowed_origins == {"http://localhost:5173"}


def test_allowed_origins_includes_public_base_url_without_trailing_slash(clean_env):
    s = Settings(_env_file=None, public_base_url="https://App.Example.test/")
    assert s.allowed_origins == {"http://localhost:5173", "https://app.example.test"}


def test_allowed_origins_normalizes_cors_entries(clean_env):
    s = Settings(_env_file=None, cors_origins="http://a.test:8080/, http://b.test", public_base_url="")
    assert s.allowed_origins == {"http://a.test:8080", "http://b.test"}


def test_production_without_secure_cookie_fails(clean_env):
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, app_env="production", secret_key="x" * 40)
    assert "SESSION_COOKIE_SECURE" in str(exc.value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", secret_key="x" * 40,
                 session_cookie_secure=False)
