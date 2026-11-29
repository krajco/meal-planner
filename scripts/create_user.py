#!/usr/bin/env python3
"""Seed uctov `patrik` a `partnerka` (ziadna verejna registracia).

Heslo sa NIKDY neberie z argumentov prikazoveho riadka. Zdroje:
  - premenna prostredia MEAL_PLANNER_PASSWORD_PATRIK / MEAL_PLANNER_PASSWORD_PARTNERKA
    (po precitani sa odstrani z prostredia procesu),
  - interaktivne cez getpass s potvrdenim.
Adresa patrika sa nacita z MEAL_PLANNER_SEED_* alebo z lokalneho suboru mimo Gitu
(pozri docstring app/services/seed_service.py). Hodnoty adresy ani hesla sa nevypisuju.

Pouzitie: python scripts/create_user.py [--username patrik partnerka]
Navratove kody: 0 = ok, 2 = chyba vstupu/konfiguracie (nic sa nezapisalo).
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys
from collections.abc import Callable, MutableMapping
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import inspect  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import build_engine  # noqa: E402
from app.services import seed_service as seed  # noqa: E402

REQUIRED_TABLES = ("users", "profiles", "shopping_settings")


def _err(message: str) -> int:
    print(f"Chyba: {message}", file=sys.stderr)
    return 2


def _obtain_password(
    username: str,
    environ: MutableMapping[str, str],
    getpass_fn: Callable[[str], str],
    interactive: bool,
) -> str:
    var = f"MEAL_PLANNER_PASSWORD_{username.upper()}"
    value = environ.pop(var, None)
    if value:
        return value
    if not interactive:
        raise seed.SeedError(f"Chýba premenná prostredia {var} (neinteraktívny režim).")
    first = getpass_fn(f"Heslo pre {username}: ")
    second = getpass_fn("Potvrdenie hesla: ")
    if first != second:
        raise seed.SeedError("Heslo a potvrdenie sa nezhodujú.")
    return first


def main(
    argv: list[str] | None = None,
    environ: MutableMapping[str, str] | None = None,
    getpass_fn: Callable[[str], str] | None = None,
    interactive: bool | None = None,
    database_url: str | None = None,
) -> int:
    environ = os.environ if environ is None else environ
    getpass_fn = getpass_fn or getpass.getpass
    if interactive is None:
        interactive = sys.stdin.isatty()

    parser = argparse.ArgumentParser(description="Vytvorí seed účty (bez verejnej registrácie).")
    parser.add_argument(
        "--username",
        nargs="+",
        default=list(seed.ALLOWED_USERNAMES),
        help="Mená účtov (povolené: patrik, partnerka); predvolene obaja.",
    )
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    usernames = list(dict.fromkeys(args.username))

    try:
        for name in usernames:
            seed.validate_username(name)
        # Adresa sa nacita a overi PRED akymkolvek zapisom.
        address = seed.load_address_defaults(environ) if seed.SETTINGS_OWNER in usernames else None

        engine = build_engine(database_url or get_settings().database_url)
        try:
            tables = set(inspect(engine).get_table_names())
            if not all(t in tables for t in REQUIRED_TABLES):
                return _err("Tabuľky neexistujú; spusti `alembic upgrade head` v adresári backend.")

            with Session(engine) as session:
                pending: list[tuple[str, str]] = []
                results: dict[str, seed.CreateResult] = {}
                for name in usernames:
                    if seed.account_exists(session, name):
                        results[name] = seed.CreateResult.EXISTS
                        continue
                    password = _obtain_password(name, environ, getpass_fn, interactive)
                    seed.validate_password(name, password)
                    pending.append((name, password))
                try:
                    for name, password in pending:
                        results[name] = seed.create_account(session, name, password, address)
                    session.commit()
                except Exception:
                    session.rollback()
                    raise
        finally:
            engine.dispose()
    except seed.SeedError as exc:
        return _err(str(exc))
    except Exception as exc:  # noqa: BLE001 - nikdy nevypisujeme detaily (mohli by niest udaje)
        return _err(f"Neočakávaná chyba ({type(exc).__name__}).")

    for name in usernames:
        label = "vytvorený" if results[name] is seed.CreateResult.CREATED else "už existuje"
        print(f"{name}: {label}")
    if (
        address is not None
        and results.get(seed.SETTINGS_OWNER) is seed.CreateResult.CREATED
        and not address.is_complete
    ):
        print(seed.ADDRESS_WARNING)
    return 0


if __name__ == "__main__":
    sys.exit(main())
