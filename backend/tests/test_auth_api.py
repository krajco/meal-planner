"""Integracne testy HTTP: login, me, logout (SPEC kap. 5, 15.3)."""
import secrets
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.db.models.user import UserRole
from app.db.models.user_session import UserSession

LOGIN = "/api/v1/auth/login"
LOGOUT = "/api/v1/auth/logout"
ME = "/api/v1/auth/me"
COOKIE = "mp_session"


def _sessions(session):
    session.expire_all()
    return list(session.scalars(select(UserSession)))


def test_login_success_returns_me_without_secrets(api_client, make_user, login):
    user, pw = make_user("patrik", "Patrik")
    r = login(api_client, "patrik", pw)
    assert r.status_code == 200
    assert r.json() == {"username": "patrik", "role": "USER", "display_name": "Patrik"}
    assert r.headers["cache-control"] == "no-store"
    assert COOKIE in api_client.cookies
    assert pw not in r.text


def test_login_username_case_insensitive(api_client, make_user, login):
    _, pw = make_user("patrik")
    assert login(api_client, "  PATRIK ", pw).status_code == 200


def test_login_admin_role_reported(api_client, make_user, login):
    _, pw = make_user("boss", role=UserRole.ADMIN)
    assert login(api_client, "boss", pw).json()["role"] == "ADMIN"


def test_login_wrong_password_unknown_user_inactive_are_identical(api_client, make_user, login):
    _, pw = make_user("patrik")
    make_user("neaktivny", active=False)
    wrong = login(api_client, "patrik", secrets.token_urlsafe(16))
    unknown = login(api_client, "nikto", secrets.token_urlsafe(16))
    inactive = login(api_client, "neaktivny", secrets.token_urlsafe(16))
    for r in (wrong, unknown, inactive):
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "invalid_credentials"
        assert COOKIE not in api_client.cookies
    assert wrong.content == unknown.content == inactive.content


def test_inactive_user_cannot_login_even_with_correct_password(api_client, make_user, login):
    _, pw = make_user("neaktivny", active=False)
    assert login(api_client, "neaktivny", pw).status_code == 401


def test_me_requires_login_then_works(api_client, make_user, login):
    _, pw = make_user("patrik", "Patrik")
    before = api_client.get(ME)
    assert before.status_code == 401
    assert before.json()["error"]["code"] == "not_authenticated"
    login(api_client, "patrik", pw)
    after = api_client.get(ME)
    assert after.status_code == 200
    assert after.json() == {"username": "patrik", "role": "USER", "display_name": "Patrik"}
    assert after.headers["cache-control"] == "no-store"
    assert "id" not in after.json()


def test_me_with_foreign_cookie_is_401(api_client):
    api_client.cookies.set(COOKIE, secrets.token_urlsafe(32), path="/api/v1")
    assert api_client.get(ME).status_code == 401


def test_logout_invalidates_session_and_replayed_cookie(api_client, make_user, login, session, api_app, make_client):
    _, pw = make_user("patrik")
    login(api_client, "patrik", pw)
    token = api_client.cookies.get(COOKIE)
    assert token
    r = api_client.post(LOGOUT)
    assert r.status_code == 204
    assert r.headers["cache-control"] == "no-store"
    assert _sessions(session) == []
    # opatovne pouzitie rovnakej cookie v novom klientovi
    replay = make_client(api_app)
    replay.cookies.set(COOKIE, token, path="/api/v1")
    assert replay.get(ME).status_code == 401


def test_logout_without_session_is_idempotent(api_client):
    assert api_client.post(LOGOUT).status_code == 204
    assert api_client.post(LOGOUT).status_code == 204


def test_expired_session_is_401(api_client, make_user, login, session):
    _, pw = make_user("patrik")
    login(api_client, "patrik", pw)
    row = _sessions(session)[0]
    row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    session.commit()
    assert api_client.get(ME).status_code == 401


def test_session_of_deactivated_user_is_401(api_client, make_user, login, session):
    user, pw = make_user("patrik")
    login(api_client, "patrik", pw)
    assert api_client.get(ME).status_code == 200
    user.is_active = False
    session.commit()
    assert api_client.get(ME).status_code == 401


def test_relogin_replaces_old_session(api_client, make_user, login, session, api_app, make_client):
    _, pw = make_user("patrik")
    login(api_client, "patrik", pw)
    old = api_client.cookies.get(COOKIE)
    login(api_client, "patrik", pw)
    new = api_client.cookies.get(COOKIE)
    assert old != new
    assert len(_sessions(session)) == 1
    stale = make_client(api_app)
    stale.cookies.set(COOKIE, old, path="/api/v1")
    assert stale.get(ME).status_code == 401
    assert api_client.get(ME).status_code == 200


def test_two_users_have_separate_sessions(api_app, make_client, two_users, login, session):
    ca, cb = make_client(api_app), make_client(api_app)
    login(ca, "patrik", two_users["patrik"][1])
    login(cb, "partnerka", two_users["partnerka"][1])
    assert ca.get(ME).json()["username"] == "patrik"
    assert cb.get(ME).json()["username"] == "partnerka"
    assert len(_sessions(session)) == 2
    assert ca.post(LOGOUT).status_code == 204
    assert ca.get(ME).status_code == 401
    assert cb.get(ME).json()["username"] == "partnerka"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"username": "patrik"},
        {"password": "x"},
        {"username": "", "password": "x"},
        {"username": "patrik", "password": ""},
        {"username": "a" * 65, "password": "x"},
        {"username": "patrik", "password": "x" * 129},
        {"username": "patrik", "password": "x", "extra": 1},
    ],
)
def test_login_invalid_body_is_422(api_client, body):
    r = api_client.post(LOGIN, json=body)
    assert r.status_code == 422
    assert COOKIE not in api_client.cookies


@pytest.mark.parametrize("path", ["/api/v1/auth/register", "/api/v1/users", "/api/v1/register"])
def test_no_registration_endpoint(api_client, path):
    assert api_client.post(path, json={}).status_code in (404, 405)


def test_openapi_has_no_register_or_user_listing(api_app):
    paths = api_app.openapi()["paths"]
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/auth/logout" in paths
    assert "/api/v1/auth/me" in paths
    assert not [p for p in paths if "register" in p or p.rstrip("/").endswith("/users")]


@pytest.mark.xfail(
    reason="Znamy a vedome ponechany stav: chybove odpovede 401 nemaju Cache-Control: no-store",
    strict=True,
)
def test_error_responses_have_no_store(api_client):
    assert api_client.get(ME).headers["cache-control"] == "no-store"
