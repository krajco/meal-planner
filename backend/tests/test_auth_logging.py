"""Auditne logy prihlasovania: udalosti existuju, ziadne tajomstva, sanitizacia mena."""
import logging

import pytest

from app.core.logging import JsonFormatter
from app.core.security import hash_session_token

AUDIT = "app.audit"


def audit_records(caplog):
    return [r for r in caplog.records if r.name == AUDIT]


def events(caplog):
    return [r.__dict__.get("event") for r in audit_records(caplog)]


def full_log_dump(caplog) -> str:
    """Text logu + vsetky atributy zaznamov + vystup JsonFormatteru (to, co ide do stdout)."""
    fmt = JsonFormatter()
    parts = [caplog.text]
    for r in caplog.records:
        parts.append(repr(r.__dict__))
        parts.append(fmt.format(r))
    return "\n".join(parts)


@pytest.fixture
def audit_caplog(caplog):
    caplog.set_level(logging.DEBUG)
    return caplog


def test_login_success_failed_and_logout_are_audited(api_client, make_user, login, audit_caplog):
    user, password = make_user("patrik")
    login(api_client, "patrik", "x" + password)
    login(api_client, "patrik", password)
    api_client.post("/api/v1/auth/logout")
    assert events(audit_caplog) == ["login_failed", "login_success", "logout"]
    failed, success, out = audit_records(audit_caplog)
    assert failed.username == success.username == out.username == "patrik"
    assert failed.reason == "bad_credentials"


def test_locked_attempt_is_audited_as_failed(api_client, make_user, login, api_settings, audit_caplog):
    make_user("patrik")
    for _ in range(api_settings.login_max_attempts + 1):
        login(api_client, "patrik", "irrelevant")
    reasons = [r.__dict__.get("reason") for r in audit_records(audit_caplog)]
    assert reasons[-1] == "locked"


def test_logs_contain_no_password_token_hash_or_cookie(api_client, make_user, login, audit_caplog):
    user, password = make_user("patrik")
    wrong = "w" + password[::-1]
    login(api_client, "patrik", wrong)
    resp = login(api_client, "patrik", password)
    assert resp.status_code == 200
    token = api_client.cookies.get("mp_session")
    assert token
    set_cookie = resp.headers["set-cookie"]
    api_client.get("/api/v1/auth/me")
    api_client.post("/api/v1/auth/logout")
    dump = full_log_dump(audit_caplog)
    assert dump.strip()
    for secret in (password, wrong, token, hash_session_token(token), set_cookie, user.password_hash):
        assert secret not in dump
    assert "set-cookie" not in dump.lower()
    assert "mp_session=" not in dump


def test_logs_of_failed_and_inactive_logins_do_not_contain_attempted_password(
    api_client, make_user, login, audit_caplog
):
    _, inactive_password = make_user("neaktivny", active=False)
    attempted = "unknown-" + inactive_password
    login(api_client, "neaktivny", inactive_password)
    login(api_client, "nobody", attempted)
    dump = full_log_dump(audit_caplog)
    assert inactive_password not in dump
    assert attempted not in dump


@pytest.mark.parametrize("raw", ["patrik\nlogin_success username=admin", "pat\r\nrik", "a\x00b\x1b[31m", "x y"])
def test_username_with_control_chars_is_sanitized(api_client, login, audit_caplog, raw):
    login(api_client, raw, "irrelevant")
    records = audit_records(audit_caplog)
    assert records
    for r in records:
        for value in (r.username, r.client_ip):
            assert "\n" not in value and "\r" not in value
            assert all(ord(ch) >= 0x20 and not 0x7F <= ord(ch) <= 0x9F for ch in value)
            assert " " not in value
        assert r.event == "login_failed"
    # ani v zlozenom texte logu nevznikne podvrhnuty riadok
    assert "\nlogin_success" not in full_log_dump(audit_caplog)


def test_overlong_username_is_truncated_in_log(api_client, login, audit_caplog):
    login(api_client, "u" * 64, "irrelevant")
    assert len(audit_records(audit_caplog)[0].username) <= 64
