import secrets

from app.core import security


def _pw() -> str:
    return secrets.token_urlsafe(16)


def test_hash_is_argon2id_and_salted():
    pw = _pw()
    h1, h2 = security.hash_password(pw), security.hash_password(pw)
    assert h1.startswith("$argon2id$")
    assert h1 != h2


def test_verify_correct_and_wrong():
    pw = _pw()
    h = security.hash_password(pw)
    assert security.verify_password(pw, h) is True
    assert security.verify_password(_pw(), h) is False


def test_verify_broken_or_empty_hash_returns_false():
    pw = _pw()
    h = security.hash_password(pw)
    assert security.verify_password(pw, "") is False
    assert security.verify_password(pw, "not-a-hash") is False
    assert security.verify_password(pw, h[:-8]) is False
    assert security.verify_password("", h) is False


def test_verify_too_long_password_false():
    h = security.hash_password(_pw())
    assert security.verify_password("a" * (security.MAX_PASSWORD_LENGTH + 1), h) is False


def test_hash_rejects_empty_and_too_long():
    for bad in ("", "a" * (security.MAX_PASSWORD_LENGTH + 1)):
        try:
            security.hash_password(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")


def test_needs_rehash():
    h = security.hash_password(_pw())
    assert security.password_needs_rehash(h) is False
    assert security.password_needs_rehash("garbage") is True


def test_dummy_verify_returns_false():
    assert security.verify_dummy_password(_pw()) is False


def test_token_generation_and_hash():
    t1, t2 = security.generate_session_token(), security.generate_session_token()
    assert t1 != t2
    assert len(t1) >= 43  # 32 bajtov v base64url
    h = security.hash_session_token(t1)
    assert len(h) == 64 and all(c in "0123456789abcdef" for c in h)
    assert h == security.hash_session_token(t1)
    assert h != t1
    assert h != security.hash_session_token(t2)


def test_constant_time_equals():
    s = secrets.token_urlsafe(8)
    assert security.constant_time_equals(s, s) is True
    assert security.constant_time_equals(s, s + "x") is False
