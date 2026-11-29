"""Seed uctov `patrik` a `partnerka` (bez FastAPI, nic sa neloguje ani nevypisuje).

Hesla: sluzba dostane heslo ako argument; nikdy ho neuklada ani nevypisuje, do DB ide iba
Argon2id hash. Zdroj hesla (premenna prostredia / getpass) riesi CLI `scripts/create_user.py`.

Vychodzia nakupna adresa Patrika sa NENACHADZA v kode ani v Gite. `load_address_defaults`
ju nacita po polia v tomto poradi priority:
  1. premenne prostredia MEAL_PLANNER_SEED_STREET, MEAL_PLANNER_SEED_CITY,
     MEAL_PLANNER_SEED_DISTRICT, MEAL_PLANNER_SEED_COUNTRY_CODE (kazda volitelna);
  2. lokalny JSON subor (mimo Gitu) `data/seed/local/patrik_shopping_defaults.json`,
     cestu mozno prepisat premennou MEAL_PLANNER_SEED_DEFAULTS_FILE.
Povolene kluce suboru: street, city, district, country_code. Adresar `data/seed/local/`
je v `.gitignore`. V Gite je iba vzor `data/seed/patrik_shopping_defaults.example.json`
s neutralnymi zastupnymi hodnotami; seed ho nikdy nenacita automaticky. Hodnoty adresy
sa nikdy neuvadzaju v chybovych spravach.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.core.security import MAX_PASSWORD_LENGTH, hash_password
from app.db.models.profile import Profile
from app.db.models.shopping_settings import PurchaseMode, ShoppingSettings
from app.db.models.user import User, UserRole
from app.repositories.profile_repository import ProfileRepository
from app.repositories.shopping_settings_repository import ShoppingSettingsRepository
from app.repositories.user_repository import UserRepository
from app.services.errors import ValidationFailed

ALLOWED_USERNAMES: tuple[str, ...] = ("patrik", "partnerka")
DISPLAY_NAMES: dict[str, str] = {"patrik": "Patrik", "partnerka": "Partnerka"}
SETTINGS_OWNER = "patrik"
MIN_PASSWORD_LENGTH = 12
MAX_FIELD_LENGTH = 128

ENV_PREFIX = "MEAL_PLANNER_SEED_"
ENV_FIELDS: dict[str, str] = {
    "street": ENV_PREFIX + "STREET",
    "city": ENV_PREFIX + "CITY",
    "district": ENV_PREFIX + "DISTRICT",
    "country_code": ENV_PREFIX + "COUNTRY_CODE",
}
ENV_FILE_VAR = ENV_PREFIX + "DEFAULTS_FILE"
DEFAULT_ADDRESS_FILE = PROJECT_ROOT / "data" / "seed" / "local" / "patrik_shopping_defaults.json"
ADDRESS_WARNING = "Adresa nie je nastavená; doplňte ju v Nastaveniach."

# Nehodnotove vychodiska (SPEC kap. 6.3), bez adresy.
SHOPPING_DEFAULTS: dict[str, object] = {
    "purchase_mode": PurchaseMode.DELIVERY,
    "search_radius_km": 5.0,
    "preferred_stores": ["Tesco", "BILLA", "Lidl", "Wolt"],
    "excluded_stores": ["Kaufland"],
    "max_stores": 3,
    "min_net_saving_for_extra_store": Decimal("2.00"),
    "postal_code": None,
    "latitude": None,
    "longitude": None,
    "delivery_notes": None,
    "include_delivery_fee": True,
    "include_minimum_order_cost": True,
    "include_travel_cost": False,
}

_COUNTRY_RE = re.compile(r"^[A-Z]{2}$")


class SeedError(ValidationFailed):
    """Chyba seedu; sprava nikdy neobsahuje heslo ani hodnoty adresy."""


class CreateResult(str, Enum):
    CREATED = "created"
    EXISTS = "exists"


@dataclass(frozen=True)
class AddressDefaults:
    # repr=False: hodnoty adresy sa nesmu dostat do logov/tracebackov cez repr.
    street: str = field(default="", repr=False)
    city: str = field(default="", repr=False)
    district: str = field(default="", repr=False)
    country_code: str = field(default="SK", repr=False)

    @property
    def is_complete(self) -> bool:
        return bool(self.street and self.city and self.district)


def _validate_field(name: str, value: object, source: str) -> str:
    if not isinstance(value, str):
        raise SeedError(f"Pole '{name}' ({source}) musí byť text.")
    value = value.strip()
    if name == "country_code":
        if value and not _COUNTRY_RE.match(value):
            raise SeedError("Pole 'country_code' musí mať dve veľké písmená.")
    elif len(value) > MAX_FIELD_LENGTH:
        raise SeedError(f"Pole '{name}' ({source}) môže mať najviac {MAX_FIELD_LENGTH} znakov.")
    return value


def _read_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        raise SeedError("Lokálny súbor s adresou sa nepodarilo prečítať.") from None
    except ValueError:
        raise SeedError("Lokálny súbor s adresou nie je platný JSON.") from None
    if not isinstance(raw, dict):
        raise SeedError("Lokálny súbor s adresou musí obsahovať JSON objekt.")
    unknown = [k for k in raw if k not in ENV_FIELDS]
    if unknown:
        raise SeedError(
            "Lokálny súbor s adresou obsahuje neznámy kľúč; povolené: "
            + ", ".join(ENV_FIELDS)
            + "."
        )
    return {k: _validate_field(k, v, "súbor") for k, v in raw.items()}


def load_address_defaults(
    environ: Mapping[str, str], file_path: Path | str | None = None
) -> AddressDefaults:
    """Nacita adresu (premenne maju prednost pred suborom po poliach). Cista funkcia."""
    if file_path is None:
        env_path = environ.get(ENV_FILE_VAR, "").strip()
        path = Path(env_path).expanduser() if env_path else DEFAULT_ADDRESS_FILE
    else:
        path = Path(file_path)

    values = _read_file(path)
    for name, var in ENV_FIELDS.items():
        raw = environ.get(var)
        if raw is None or not raw.strip():
            continue
        values[name] = _validate_field(name, raw, f"premenná {var}")
    return AddressDefaults(
        street=values.get("street", ""),
        city=values.get("city", ""),
        district=values.get("district", ""),
        country_code=values.get("country_code") or "SK",
    )


def validate_username(username: str) -> None:
    if username not in ALLOWED_USERNAMES:
        raise SeedError("Meno používateľa nie je v zozname povolených (patrik, partnerka).")


def validate_password(username: str, password: str) -> None:
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise SeedError(f"Heslo musí mať aspoň {MIN_PASSWORD_LENGTH} znakov.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise SeedError(f"Heslo môže mať najviac {MAX_PASSWORD_LENGTH} znakov.")
    if password.casefold() == username.casefold():
        raise SeedError("Heslo sa nesmie rovnať používateľskému menu.")


def account_exists(session: Session, username: str) -> bool:
    return UserRepository(session).get_by_username(username) is not None


def create_account(
    session: Session,
    username: str,
    password: str,
    address_defaults: AddressDefaults | None = None,
) -> CreateResult:
    """Vytvori User + Profile (+ ShoppingSettings pre patrika). Iba flush, commit robi volajuci
    (viac uctov sa tak zapise atomicky). Existujuci ucet sa nemeni."""
    validate_username(username)
    users = UserRepository(session)
    if users.get_by_username(username) is not None:
        return CreateResult.EXISTS
    validate_password(username, password)

    user = users.add(
        User(
            username=username,
            password_hash=hash_password(password),
            role=UserRole.USER,
            is_active=True,
        )
    )
    profile = ProfileRepository(session).add(
        Profile(user_id=user.id, display_name=DISPLAY_NAMES[username])
    )
    if username == SETTINGS_OWNER:
        addr = address_defaults or AddressDefaults()
        ShoppingSettingsRepository(session).add(
            ShoppingSettings(
                profile_id=profile.id,
                street=addr.street,
                city=addr.city,
                district=addr.district,
                country_code=addr.country_code,
                **{
                    k: (list(v) if isinstance(v, list) else v)
                    for k, v in SHOPPING_DEFAULTS.items()
                },
            )
        )
    return CreateResult.CREATED
