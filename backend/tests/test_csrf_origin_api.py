"""Origin/CSRF ochrana mutacii (kap. 5.2, predpoklad 7)."""
import secrets

import pytest

TEST_ORIGIN = "http://localhost:5173"  # = predvolene CORS_ORIGINS (conftest)
FOREIGN_ORIGIN = "http://evil.invalid"

LOGIN = "/api/v1/auth/login"
LOGOUT = "/api/v1/auth/logout"
PROFILE = "/api/v1/profile"
SETTINGS = "/api/v1/profile/shopping-settings"


def creds(make_user):
    user, password = make_user("patrik", "Patrik")
    return {"username": user.username, "password": password}


def no_origin(client):
    client.headers.pop("Origin", None)
    return client


def assert_origin_denied(resp):
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "origin_not_allowed"


def test_login_without_origin_forbidden(api_app, make_client, make_user):
    body = creds(make_user)
    c = make_client(api_app, origin=None)
    resp = c.post(LOGIN, json=body)
    assert_origin_denied(resp)
    assert "set-cookie" not in resp.headers


def test_login_with_foreign_origin_forbidden(api_app, make_client, make_user):
    body = creds(make_user)
    c = make_client(api_app, origin=FOREIGN_ORIGIN)
    resp = c.post(LOGIN, json=body)
    assert_origin_denied(resp)
    assert "set-cookie" not in resp.headers
    assert c.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize("bad", ["null", "", "localhost:5173", "http://localhost:5174", "https://localhost:5173"])
def test_login_with_malformed_or_near_miss_origin_forbidden(api_app, make_client, make_user, bad):
    body = creds(make_user)
    c = make_client(api_app, origin=TEST_ORIGIN)
    resp = c.post(LOGIN, json=body, headers={"Origin": bad})
    assert_origin_denied(resp)


def test_foreign_origin_does_not_count_as_login_failure(api_app, make_client, make_user):
    """Origin sa kontroluje pred limiterom: cudzi Origin nezablokuje obet."""
    body = creds(make_user)
    c = make_client(api_app, origin=FOREIGN_ORIGIN)
    for _ in range(30):
        assert c.post(LOGIN, json={**body, "password": secrets.token_urlsafe(8)}).status_code == 403
    ok = make_client(api_app)
    assert ok.post(LOGIN, json=body).status_code == 200


def test_logout_without_or_foreign_origin_forbidden_and_session_kept(logged_in_client):
    c = logged_in_client
    foreign = c.post(LOGOUT, headers={"Origin": FOREIGN_ORIGIN})
    assert_origin_denied(foreign)
    no_origin(c)
    assert_origin_denied(c.post(LOGOUT))
    assert c.get("/api/v1/auth/me").status_code == 200  # GET nevyzaduje Origin, session ostala


@pytest.mark.parametrize("url", [PROFILE, SETTINGS])
def test_patch_profile_endpoints_without_origin_forbidden(logged_in_client, url):
    c = no_origin(logged_in_client)
    body = {"display_name": "X"} if url == PROFILE else {"city": "X"}
    assert_origin_denied(c.patch(url, json=body))


@pytest.mark.parametrize("url", [PROFILE, SETTINGS])
def test_patch_profile_endpoints_with_foreign_origin_forbidden(logged_in_client, url):
    body = {"display_name": "X"} if url == PROFILE else {"city": "X"}
    assert_origin_denied(logged_in_client.patch(url, json=body, headers={"Origin": FOREIGN_ORIGIN}))


def test_foreign_origin_mutation_with_valid_cookie_changes_nothing(logged_in_client):
    c = logged_in_client
    before = c.get(PROFILE).json()
    shopping_before = c.get(SETTINGS).json()
    assert c.patch(PROFILE, json={"display_name": "Hacked"}, headers={"Origin": FOREIGN_ORIGIN}).status_code == 403
    assert c.patch(SETTINGS, json={"city": "Hacked"}, headers={"Origin": FOREIGN_ORIGIN}).status_code == 403
    assert c.get(PROFILE).json() == before
    assert c.get(SETTINGS).json() == shopping_before
    no_origin(c)
    assert c.patch(PROFILE, json={"display_name": "Hacked"}).status_code == 403
    assert c.get(PROFILE).json() == before


def test_allowed_cors_origin_passes(api_app, make_client, make_user):
    body = creds(make_user)
    c = make_client(api_app, origin=TEST_ORIGIN)
    assert c.post(LOGIN, json=body).status_code == 200
    assert c.patch(PROFILE, json={"display_name": "Nove"}).status_code == 200
    assert c.post(LOGOUT).status_code == 204


def test_origin_matching_host_passes(api_app, make_client, make_user):
    body = creds(make_user)
    c = make_client(api_app, origin="http://testserver")
    assert c.post(LOGIN, json=body).status_code == 200
    assert c.patch(PROFILE, json={"display_name": "Nove"}).status_code == 200


def test_origin_matching_host_with_other_scheme_is_rejected(api_app, make_client, make_user):
    body = creds(make_user)
    c = make_client(api_app, origin="https://testserver")  # base_url je http
    assert_origin_denied(c.post(LOGIN, json=body))


def test_origin_case_and_trailing_slash_normalized(api_app, make_client, make_user):
    body = creds(make_user)
    c = make_client(api_app, origin="HTTP://LOCALHOST:5173/")
    assert c.post(LOGIN, json=body).status_code == 200


def test_public_base_url_adds_allowed_origin(make_api_app, api_settings, make_client, make_user):
    body = creds(make_user)
    public = "https://meals.example.test"
    app_without = make_api_app(api_settings)
    assert_origin_denied(make_client(app_without, origin=public).post(LOGIN, json=body))
    app_with = make_api_app(api_settings.model_copy(update={"public_base_url": public + "/"}))
    assert make_client(app_with, origin=public).post(LOGIN, json=body).status_code == 200


def test_get_does_not_require_origin(logged_in_client, api_app, make_client):
    c = no_origin(logged_in_client)
    assert c.get("/api/v1/auth/me").status_code == 200
    assert c.get(PROFILE).status_code == 200
    assert c.get(SETTINGS).status_code == 200
    anonymous = make_client(api_app, origin=None)
    assert anonymous.get("/api/v1/auth/me").status_code == 401  # 401, nie 403


def test_403_does_not_reveal_allowed_origins(api_app, make_client, make_user, api_settings):
    body = creds(make_user)
    resp = make_client(api_app, origin=FOREIGN_ORIGIN).post(LOGIN, json=body)
    assert resp.status_code == 403
    text = (resp.text + str(dict(resp.headers))).lower()
    assert "localhost" not in text
    assert "5173" not in text
    assert "testserver" not in text
    assert "access-control-allow-origin" not in resp.headers
    assert set(resp.json()["error"]) == {"code", "message"}


def test_no_register_endpoint_even_with_valid_origin(api_client):
    for path in ("/api/v1/auth/register", "/api/v1/users"):
        assert api_client.post(path, json={}).status_code in (404, 405)
