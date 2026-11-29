"""Hashovanie hesiel (Argon2id) a session tokeny. Bez FastAPI, nic sa neloguje."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

MAX_PASSWORD_LENGTH = 128
SESSION_TOKEN_BYTES = 32

# PasswordHasher je bezstavovy (parametre kniznice, nahodny salt pre kazdy hash).
_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    if not isinstance(password, str) or not password:
        raise ValueError("Heslo nesmie byt prazdne.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Heslo moze mat najviac {MAX_PASSWORD_LENGTH} znakov.")
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """True iba pri zhode. Pri poskodenom/prazdnom hashi alebo zlom vstupe vracia False."""
    if (
        not isinstance(password, str)
        or not isinstance(password_hash, str)
        or not password_hash
        or len(password) > MAX_PASSWORD_LENGTH
    ):
        return False
    try:
        return bool(_hasher.verify(password_hash, password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    try:
        return _hasher.check_needs_rehash(password_hash)
    except (InvalidHashError, VerificationError, ValueError, TypeError):
        return True


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    # Nahodne heslo za behu; nikdy sa nezhoduje so vstupom a nikde sa neuklada.
    return _hasher.hash(secrets.token_urlsafe(24))


def verify_dummy_password(password: str) -> bool:
    """Overenie voci fixnemu dummy hashu (casovo zhodne s realnym overenim). Vzdy False."""
    verify_password(password, _dummy_hash())
    return False


def generate_session_token() -> str:
    return secrets.token_urlsafe(SESSION_TOKEN_BYTES)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
