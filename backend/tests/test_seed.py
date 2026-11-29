"""Testy seed sluzby a CLI scripts/create_user.py. Vsetko I/O v tmp_path, hesla za behu."""
import importlib.util
import json
import logging
import os
import secrets
import subprocess
import sys

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models.profile import Profile
from app.db.models.shopping_settings import ShoppingSettings
from app.db.models.user import User, UserRole
from app.db.session import build_engine
from app.services import seed_service as seed
from tests.conftest import PROJECT_ROOT

SCRIPT = PROJECT_ROOT / "scripts" / "create_user.py"
EXAMPLE = PROJECT_ROOT / "data" / "seed" / "patrik_shopping_defaults.example.json"
WARNING = "Adresa nie je nastavená; doplňte ju v Nastaveniach."
ADDR = {"street": "Testovacia ulica 1", "city": "Testovacie mesto", "district": "Testovacia časť"}

_spec = importlib.util.spec_from_file_location("create_user_cli", SCRIPT)
cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cli)


def pw() -> str:
    return secrets.token_urlsafe(18)


@pytest.fixture
def env(tmp_path):
    """Cista mapa prostredia (bez MEAL_PLANNER_*), cesta k lokalnemu suboru v tmp_path."""
    return {"MEAL_PLANNER_SEED_DEFAULTS_FILE": str(tmp_path / "local.json")}


def run(db_url, env, argv=None, **kw):
    return cli.main(argv or [], environ=env, database_url=db_url, interactive=False, **kw)


def rows(engine):
    with sessionmaker(bind=engine)() as s:
        return (
            s.scalars(select(User)).all(),
            s.scalars(select(Profile)).all(),
            s.scalars(select(ShoppingSettings)).all(),
        )


def both_passwords(env):
    p = {"patrik": pw(), "partnerka": pw()}
    env["MEAL_PLANNER_PASSWORD_PATRIK"] = p["patrik"]
    env["MEAL_PLANNER_PASSWORD_PARTNERKA"] = p["partnerka"]
    return p


def test_seed_creates_both_accounts(engine, db_url, env, tmp_path, capsys, caplog):
    (tmp_path / "local.json").write_text(json.dumps(ADDR), encoding="utf-8")
    p = both_passwords(env)
    with caplog.at_level(logging.DEBUG):
        assert run(db_url, env) == 0
    out = capsys.readouterr()
    users, profiles, settings = rows(engine)
    assert {u.username for u in users} == {"patrik", "partnerka"}
    assert all(u.role == UserRole.USER and u.is_active for u in users)
    assert all(u.password_hash.startswith("$argon2id$") for u in users)
    assert {pr.display_name for pr in profiles} == {"Patrik", "Partnerka"}
    assert len(settings) == 1
    s = settings[0]
    assert (s.street, s.city, s.district) == (ADDR["street"], ADDR["city"], ADDR["district"])
    assert s.purchase_mode.value == "delivery"
    assert s.search_radius_km == 5
    assert s.preferred_stores == ["Tesco", "BILLA", "Lidl", "Wolt"]
    assert s.excluded_stores == ["Kaufland"]
    assert s.max_stores == 3
    assert str(s.min_net_saving_for_extra_store) == "2.00"
    assert s.postal_code is None and s.latitude is None and s.longitude is None
    assert s.delivery_notes is None
    # Zdroj hesla sa po precitani odstrani z prostredia.
    assert "MEAL_PLANNER_PASSWORD_PATRIK" not in env
    blob = out.out + out.err + caplog.text + " ".join(u.password_hash for u in users)
    for secret in [*p.values(), *ADDR.values()]:
        assert secret not in out.out + out.err + caplog.text
    assert p["patrik"] not in blob
    assert WARNING not in out.out


def test_env_vars_override_file_per_field(engine, db_url, env, tmp_path):
    (tmp_path / "local.json").write_text(json.dumps(ADDR), encoding="utf-8")
    env["MEAL_PLANNER_SEED_CITY"] = "Iné testovacie mesto"
    env["MEAL_PLANNER_PASSWORD_PATRIK"] = pw()
    assert run(db_url, env, ["--username", "patrik"]) == 0
    _, _, settings = rows(engine)
    assert settings[0].city == "Iné testovacie mesto"
    assert settings[0].street == ADDR["street"]
    assert settings[0].district == ADDR["district"]


def test_missing_address_warns_and_uses_empty(engine, db_url, env, capsys):
    both_passwords(env)
    assert run(db_url, env) == 0
    out = capsys.readouterr().out
    assert WARNING in out
    _, _, settings = rows(engine)
    s = settings[0]
    assert (s.street, s.city, s.district) == ("", "", "")
    assert s.country_code == "SK" and s.max_stores == 3


def test_partial_address_warns(engine, db_url, env, capsys):
    env["MEAL_PLANNER_SEED_CITY"] = "Testovacie mesto"
    both_passwords(env)
    assert run(db_url, env) == 0
    assert WARNING in capsys.readouterr().out
    _, _, settings = rows(engine)
    assert settings[0].city == "Testovacie mesto" and settings[0].street == ""


def test_example_not_loaded_automatically(engine, db_url, env, capsys):
    # Bez MEAL_PLANNER_SEED_DEFAULTS_FILE sa pouzije predvolena cesta data/seed/local/...,
    # nie vzor; v DB nesmu byt zastupne hodnoty.
    env.pop("MEAL_PLANNER_SEED_DEFAULTS_FILE")
    if seed.DEFAULT_ADDRESS_FILE.exists():
        pytest.skip("lokalny subor existuje na tomto stroji")
    both_passwords(env)
    assert run(db_url, env) == 0
    _, _, settings = rows(engine)
    assert settings[0].street != "Ulica" and settings[0].city != "Mesto"


def test_example_is_valid_pattern():
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert set(data) <= set(seed.ENV_FIELDS)
    assert data == {
        "street": "Ulica",
        "city": "Mesto",
        "district": "Mestská časť",
        "country_code": "SK",
    }
    loaded = seed.load_address_defaults({}, EXAMPLE)
    assert loaded.is_complete and loaded.country_code == "SK"


def test_gitignore_covers_local_not_example():
    lines = [ln.strip() for ln in (PROJECT_ROOT / ".gitignore").read_text("utf-8").splitlines()]
    assert "data/seed/local/" in lines
    rel = EXAMPLE.relative_to(PROJECT_ROOT).as_posix()
    assert not rel.startswith("data/seed/local/")
    assert "!/data/" in lines  # data/ je povolena, vzor nie je ignorovany


@pytest.mark.parametrize(
    "content",
    [
        "{nie json",
        json.dumps({"street": "Testovacia ulica", "unknown": "x"}),
        json.dumps({"street": 123}),
        json.dumps({"street": "Testovacia ulica " + "x" * 200}),
        json.dumps({"street": "Testovacia ulica", "country_code": "sk"}),
        json.dumps(["Testovacia ulica"]),
    ],
)
def test_bad_local_file_rc2_nothing_written(engine, db_url, env, tmp_path, capsys, content):
    (tmp_path / "local.json").write_text(content, encoding="utf-8")
    both_passwords(env)
    assert run(db_url, env) == 2
    out = capsys.readouterr()
    assert "Testovacia" not in out.out + out.err
    users, profiles, settings = rows(engine)
    assert not users and not profiles and not settings


def test_idempotent_second_run(engine, db_url, env, tmp_path, capsys):
    (tmp_path / "local.json").write_text(json.dumps(ADDR), encoding="utf-8")
    both_passwords(env)
    assert run(db_url, env) == 0
    before = [(u.username, u.password_hash) for u in rows(engine)[0]]
    (tmp_path / "local.json").write_text(json.dumps({"street": "Zmenena"}), encoding="utf-8")
    both_passwords(env)
    capsys.readouterr()
    assert run(db_url, env) == 0
    out = capsys.readouterr().out
    assert out.count("už existuje") == 2 and WARNING not in out
    users, _, settings = rows(engine)
    assert [(u.username, u.password_hash) for u in users] == before
    assert len(settings) == 1 and settings[0].street == ADDR["street"]


@pytest.mark.parametrize("kind", ["short", "same", "bad_user"])
def test_invalid_input_writes_nothing(engine, db_url, env, capsys, kind):
    argv = ["--username", "patrik"]
    if kind == "short":
        env["MEAL_PLANNER_PASSWORD_PATRIK"] = "kratke1"
    elif kind == "same":
        env["MEAL_PLANNER_PASSWORD_PATRIK"] = "patrik"
    else:
        argv = ["--username", "admin"]
        env["MEAL_PLANNER_PASSWORD_ADMIN"] = pw()
    assert run(db_url, env, argv) == 2
    assert not any(rows(engine))


def test_second_account_invalid_rolls_back_first(engine, db_url, env):
    env["MEAL_PLANNER_PASSWORD_PATRIK"] = pw()
    env["MEAL_PLANNER_PASSWORD_PARTNERKA"] = "kratke"
    assert run(db_url, env) == 2
    assert not any(rows(engine))


def test_non_interactive_without_env_names_only_variable(engine, db_url, env, capsys):
    assert run(db_url, env, ["--username", "patrik"]) == 2
    err = capsys.readouterr().err
    assert "MEAL_PLANNER_PASSWORD_PATRIK" in err
    assert not any(rows(engine))


def test_interactive_getpass_confirmation(engine, db_url, env):
    good = pw()
    answers = iter([good, good])
    rc = cli.main(
        ["--username", "patrik"], environ=env, database_url=db_url,
        interactive=True, getpass_fn=lambda _p: next(answers),
    )
    assert rc == 0
    answers = iter([pw(), pw()])
    rc = cli.main(
        ["--username", "partnerka"], environ=env, database_url=db_url,
        interactive=True, getpass_fn=lambda _p: next(answers),
    )
    assert rc == 2
    assert [u.username for u in rows(engine)[0]] == ["patrik"]


def test_missing_tables_clear_error(db_url, env, capsys):
    both_passwords(env)
    assert run(db_url, env) == 2
    assert "alembic upgrade head" in capsys.readouterr().err


def test_no_password_cli_argument():
    # argparse chybu main() premeni na navratovy kod 2
    assert cli.main(["--password", "x"], environ={}, database_url="sqlite://") == 2


def test_no_registration_endpoint(client):
    paths = {getattr(r, "path", "") for r in client.app.routes}
    assert not any("register" in p or "signup" in p for p in paths)


def test_subprocess_end_to_end(tmp_path):
    db = tmp_path / "sub.db"
    url = f"sqlite:///{db}"
    eng = build_engine(url)
    Base.metadata.create_all(eng)
    eng.dispose()
    (tmp_path / "local.json").write_text(json.dumps(ADDR), encoding="utf-8")
    p = {"patrik": pw(), "partnerka": pw()}
    env = {k: v for k, v in os.environ.items() if not k.startswith("MEAL_PLANNER_")}
    env.update(
        DATABASE_URL=url,
        APP_ENV="test",
        MEAL_PLANNER_SEED_DEFAULTS_FILE=str(tmp_path / "local.json"),
        MEAL_PLANNER_PASSWORD_PATRIK=p["patrik"],
        MEAL_PLANNER_PASSWORD_PARTNERKA=p["partnerka"],
    )
    args = [sys.executable, str(SCRIPT)]
    r = subprocess.run(args, env=env, cwd=tmp_path, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stderr
    assert "patrik: vytvorený" in r.stdout
    for secret in [*p.values(), *ADDR.values()]:
        assert secret not in r.stdout + r.stderr
    assert not any(secret in " ".join(args) for secret in p.values())
    eng = build_engine(url)
    users = rows(eng)[0]
    eng.dispose()
    assert len(users) == 2
    assert all(u.password_hash.startswith("$argon2id$") for u in users)
    raw = db.read_bytes()
    assert not any(secret.encode() in raw for secret in p.values())
    r2 = subprocess.run(args, env=env, cwd=tmp_path, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert r2.returncode == 0 and r2.stdout.count("už existuje") == 2
