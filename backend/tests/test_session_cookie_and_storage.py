"""Atributy Set-Cookie a uloženie session tokenu (iba SHA-256 digest)."""
import hashlib
import re
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text

from app.db.models.user_session import UserSession

LOGIN = "/api/v1/auth/login"
LOGOUT = "/api/v1/auth/logout"
COOKIE = "mp_session"


def _attrs(set_cookie: str) -> dict[str, str | bool]:
    parts = [p.strip() for p in set_cookie.split(";")]
    out: dict[str, str | bool] = {"_value": parts[0].split("=", 1)[1]}
    for p in parts[1:]:
        k, _, v = p.partition("=")
        out[k.lower()] = v if _ else True
    return out


def _set_cookie(resp) -> str:
    headers = resp.headers.get_list("set-cookie")
    assert len(headers) == 1
    return headers[0]


@pytest.mark.parametrize("secure", [False, True])
def test_login_cookie_attributes(secure, request, make_api_app, make_client, make_user, login,
                                 api_settings, secure_settings):
    cfg = secure_settings if secure else api_settings
    app = make_api_app(cfg)
    client = make_client(app, base_url="https://testserver" if secure else "http://testserver")
    _, pw = make_user("patrik")
    r = login(client, "patrik", pw)
    assert r.status_code == 200
    attrs = _attrs(_set_cookie(r))
    assert set_cookie_name(_set_cookie(r)) == COOKIE
    assert attrs["httponly"] is True
    assert str(attrs["samesite"]).lower() == "lax"
    assert attrs["path"] == "/api/v1"
    assert attrs["max-age"] == str(cfg.session_ttl_hours * 3600)
    assert ("secure" in attrs) is secure
    token = attrs["_value"]
    assert token and token not in r.text


def set_cookie_name(header: str) -> str:
    return header.split("=", 1)[0]


@pytest.mark.parametrize("secure", [False, True])
def test_logout_clears_cookie(secure, make_api_app, make_client, make_user, login,
                              api_settings, secure_settings):
    cfg = secure_settings if secure else api_settings
    client = make_client(
        make_api_app(cfg), base_url="https://testserver" if secure else "http://testserver"
    )
    _, pw = make_user("patrik")
    login(client, "patrik", pw)
    r = client.post(LOGOUT)
    assert r.status_code == 204
    header = _set_cookie(r)
    attrs = _attrs(header)
    assert set_cookie_name(header) == COOKIE
    assert attrs["_value"] in ("", '""')
    assert attrs["path"] == "/api/v1"
    assert attrs["max-age"] == "0"
    assert attrs["httponly"] is True
    assert ("secure" in attrs) is secure
    assert client.cookies.get(COOKIE) is None


def test_secure_cookie_not_sent_over_http(make_api_app, make_client, make_user, login, secure_settings):
    """Dokaz, ze Secure je skutocne vynutene klientom: cez http cookie nepride."""
    client = make_client(make_api_app(secure_settings), base_url="http://testserver")
    _, pw = make_user("patrik")
    login(client, "patrik", pw)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_cookie_value_not_in_any_response_body(api_client, make_user, login):
    _, pw = make_user("patrik")
    r = login(api_client, "patrik", pw)
    token = api_client.cookies.get(COOKIE)
    assert token
    bodies = [r.text, api_client.get("/api/v1/auth/me").text]
    for b in bodies:
        assert token not in b


def test_db_stores_only_sha256_of_token(api_client, make_user, login, session, engine):
    user, pw = make_user("patrik")
    before = datetime.now(timezone.utc)
    login(api_client, "patrik", pw)
    token = api_client.cookies.get(COOKIE)
    session.expire_all()
    rows = list(session.scalars(select(UserSession)))
    assert len(rows) == 1
    row = rows[0]
    assert row.user_id == user.id
    assert row.token_hash == hashlib.sha256(token.encode()).hexdigest()
    assert re.fullmatch(r"[0-9a-f]{64}", row.token_hash)
    assert row.token_hash != token
    ttl = timedelta(hours=168)
    assert abs((row.expires_at - (before + ttl)).total_seconds()) < 60
    assert row.expires_at.tzinfo is not None
    # surovy token nie je v ziadnom stlpci ani LIKE hladanim
    with engine.connect() as conn:
        found = conn.execute(
            text(
                "SELECT COUNT(*) FROM sessions WHERE token_hash LIKE :p "
                "OR CAST(id AS TEXT) LIKE :p OR CAST(user_id AS TEXT) LIKE :p "
                "OR CAST(created_at AS TEXT) LIKE :p OR CAST(expires_at AS TEXT) LIKE :p"
            ),
            {"p": f"%{token}%"},
        ).scalar_one()
    assert found == 0


def test_raw_token_not_anywhere_in_database_file(api_client, make_user, login, tmp_path, engine):
    _, pw = make_user("patrik")
    login(api_client, "patrik", pw)
    token = api_client.cookies.get(COOKIE)
    engine.dispose()
    blob = b"".join(p.read_bytes() for p in tmp_path.glob("test.db*"))
    assert token.encode() not in blob


def test_logout_deletes_row(api_client, make_user, login, session):
    _, pw = make_user("patrik")
    login(api_client, "patrik", pw)
    assert len(list(session.scalars(select(UserSession)))) == 1
    api_client.post(LOGOUT)
    session.expire_all()
    assert list(session.scalars(select(UserSession))) == []


def test_ttl_follows_settings(make_api_app, make_client, make_user, login, api_settings, session):
    cfg = api_settings.model_copy(update={"session_ttl_hours": 2})
    client = make_client(make_api_app(cfg))
    _, pw = make_user("patrik")
    r = login(client, "patrik", pw)
    assert _attrs(_set_cookie(r))["max-age"] == "7200"
    session.expire_all()
    row = session.scalars(select(UserSession)).one()
    delta = row.expires_at - row.created_at
    assert abs(delta.total_seconds() - 7200) < 5
