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


# ---------------------------------------------------------------------------
# Fixtury Fazy 2 (API s autentifikaciou). Pouzivaju T10, T11 aj T12.
# Kazda aplikacia ma vlastnu DB v tmp_path a vlastny LoginRateLimiter
# (vytvara sa lazy na app.state, takze medzi testami sa nic nezdiela).
# ---------------------------------------------------------------------------
import secrets  # noqa: E402
from collections.abc import Callable  # noqa: E402

from app.api.deps import get_db  # noqa: E402
from app.db.models.profile import Profile  # noqa: E402
from app.db.models.user import User, UserRole  # noqa: E402
from app.core.security import hash_password  # noqa: E402

TEST_ORIGIN = "http://localhost:5173"  # zhoduje sa s predvolenym CORS_ORIGINS
FOREIGN_ORIGIN = "http://evil.invalid"


@pytest.fixture
def api_settings(settings) -> Settings:
    """Nastavenia pre API testy: necookie Secure, povoleny Origin z CORS_ORIGINS."""
    return settings.model_copy(update={"session_cookie_secure": False, "cors_origins": TEST_ORIGIN})


@pytest.fixture
def secure_settings(api_settings) -> Settings:
    """Variant s session_cookie_secure=True."""
    return api_settings.model_copy(update={"session_cookie_secure": True})


@pytest.fixture
def make_api_app(engine) -> Callable[[Settings], object]:
    """Tovaren aplikacii: DB z `engine` (tmp_path), prekryte get_db a settings_dep."""
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def _make(app_settings: Settings):
        app = create_app()

        def _get_db():
            db = factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[settings_dep] = lambda: app_settings
        app.dependency_overrides[get_db] = _get_db
        return app

    return _make


@pytest.fixture
def api_app(make_api_app, api_settings):
    return make_api_app(api_settings)


@pytest.fixture
def make_client() -> Callable[..., TestClient]:
    """Tovaren klientov nad jednou aplikaciou (kazdy ma vlastny cookie jar).

    Vychodzia hlavicka Origin je povoleny origin; `origin=None` ju vynecha.
    Pouzi base_url="https://testserver" pre Secure cookie.
    """
    opened: list[TestClient] = []

    def _make(
        app, *, origin: str | None = TEST_ORIGIN, base_url: str = "http://testserver"
    ) -> TestClient:
        headers = {"Origin": origin} if origin else {}
        c = TestClient(app, base_url=base_url, headers=headers)
        c.__enter__()
        opened.append(c)
        return c

    yield _make
    for c in opened:
        c.__exit__(None, None, None)


@pytest.fixture
def api_client(api_app, make_client) -> TestClient:
    return make_client(api_app)


@pytest.fixture
def make_user(session) -> Callable[..., tuple[User, str]]:
    """Vytvori pouzivatela + Profile s heslom generovanym za behu."""

    def _make(
        username: str,
        display_name: str | None = None,
        role: UserRole = UserRole.USER,
        active: bool = True,
    ) -> tuple[User, str]:
        password = secrets.token_urlsafe(16)
        user = User(
            username=username,
            password_hash=hash_password(password),
            role=role,
            is_active=active,
        )
        user.profile = Profile(display_name=display_name or username.capitalize())
        session.add(user)
        session.commit()
        return user, password

    return _make


@pytest.fixture
def two_users(make_user) -> dict[str, tuple[User, str]]:
    """Dvaja pouzivatelia pre testy izolacie (T12)."""
    return {
        "patrik": make_user("patrik", "Patrik"),
        "partnerka": make_user("partnerka", "Partnerka"),
    }


@pytest.fixture
def login() -> Callable[..., object]:
    def _login(client: TestClient, username: str, password: str):
        return client.post("/api/v1/auth/login", json={"username": username, "password": password})

    return _login


@pytest.fixture
def logged_in_client(api_app, make_client, make_user, login) -> TestClient:
    """Klient prihlaseny ako `patrik` (user dostupny ako `client.user`)."""
    user, password = make_user("patrik", "Patrik")
    c = make_client(api_app)
    resp = login(c, user.username, password)
    assert resp.status_code == 200
    c.user = user  # type: ignore[attr-defined]
    return c
