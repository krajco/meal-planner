"""Brute-force ochrana prihlasovania na urovni HTTP (kap. 5.2). Hodiny su injektovane, ziadny sleep."""
import secrets

import pytest
from fastapi.testclient import TestClient

from app.services.login_rate_limiter import LoginRateLimiter

MAX_ATTEMPTS = 3
WINDOW = 60
LOCKOUT = 100
LOGIN = "/api/v1/auth/login"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock(api_app) -> FakeClock:
    c = FakeClock()
    api_app.state.login_rate_limiter = LoginRateLimiter(
        max_attempts=MAX_ATTEMPTS, window_seconds=WINDOW, lockout_seconds=LOCKOUT, clock=c
    )
    return c


def bad_password() -> str:
    return secrets.token_urlsafe(16)


def fail(client, username, n=1):
    return [login_raw(client, username, bad_password()) for _ in range(n)]


def login_raw(client, username, password):
    return client.post(LOGIN, json={"username": username, "password": password})


def test_lockout_after_max_failures_with_retry_after(api_client, clock, make_user):
    make_user("patrik")
    statuses = [r.status_code for r in fail(api_client, "patrik", MAX_ATTEMPTS)]
    assert statuses == [401] * MAX_ATTEMPTS
    resp = login_raw(api_client, "patrik", bad_password())
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "too_many_attempts"
    assert int(resp.headers["Retry-After"]) == LOCKOUT
    assert resp.headers["Cache-Control"] == "no-store"


def test_correct_password_during_lockout_still_429(api_client, clock, make_user):
    _, password = make_user("patrik")
    fail(api_client, "patrik", MAX_ATTEMPTS)
    resp = login_raw(api_client, "patrik", password)
    assert resp.status_code == 429
    assert "mp_session" not in resp.headers.get("set-cookie", "")
    assert api_client.get("/api/v1/auth/me").status_code == 401


def test_retry_after_shrinks_and_login_works_after_lockout(api_client, clock, make_user):
    _, password = make_user("patrik")
    fail(api_client, "patrik", MAX_ATTEMPTS)
    clock.advance(40)
    resp = login_raw(api_client, "patrik", password)
    assert resp.status_code == 429
    assert int(resp.headers["Retry-After"]) == LOCKOUT - 40
    clock.advance(LOCKOUT - 40)
    assert login_raw(api_client, "patrik", password).status_code == 200
    assert api_client.get("/api/v1/auth/me").status_code == 200


def test_failures_outside_window_do_not_accumulate(api_client, clock, make_user):
    make_user("patrik")
    fail(api_client, "patrik", MAX_ATTEMPTS - 1)
    clock.advance(WINDOW + 1)
    statuses = [r.status_code for r in fail(api_client, "patrik", MAX_ATTEMPTS - 1)]
    assert statuses == [401] * (MAX_ATTEMPTS - 1)


def test_username_case_insensitive_key(api_client, clock, make_user):
    make_user("patrik")
    fail(api_client, "patrik", 1)
    fail(api_client, "PATRIK", 1)
    fail(api_client, " Patrik ", 1)
    assert login_raw(api_client, "patrik", bad_password()).status_code == 429


def test_locking_one_username_does_not_block_another(api_client, clock, make_user):
    make_user("patrik")
    _, other_password = make_user("partnerka")
    fail(api_client, "patrik", MAX_ATTEMPTS)
    assert login_raw(api_client, "patrik", bad_password()).status_code == 429
    assert login_raw(api_client, "partnerka", other_password).status_code == 200


def test_successful_login_resets_counter(api_client, clock, make_user):
    _, password = make_user("patrik")
    fail(api_client, "patrik", MAX_ATTEMPTS - 1)
    assert login_raw(api_client, "patrik", password).status_code == 200
    statuses = [r.status_code for r in fail(api_client, "patrik", MAX_ATTEMPTS)]
    assert statuses == [401] * MAX_ATTEMPTS  # bez resetu by uz posledny bol 429
    assert login_raw(api_client, "patrik", bad_password()).status_code == 429


def test_unknown_usernames_are_limited_too(api_client, clock):
    statuses = [r.status_code for r in fail(api_client, "nobody", MAX_ATTEMPTS + 1)]
    assert statuses == [401] * MAX_ATTEMPTS + [429]


def test_separate_ip_limit_blocks_other_usernames_but_not_other_ips(
    api_app, clock, make_user, make_client
):
    _, password = make_user("patrik")
    ip_limit = MAX_ATTEMPTS * 4
    with TestClient(api_app, client=("198.51.100.10", 50000), headers={"Origin": "http://localhost:5173"}) as a:
        # kazde meno zlyha iba raz: limit mena sa nedosiahne, iba limit IP
        statuses = [login_raw(a, f"user{i}", bad_password()).status_code for i in range(ip_limit)]
        assert statuses == [401] * ip_limit
        blocked = login_raw(a, "patrik", password)
        assert blocked.status_code == 429
        assert "Retry-After" in blocked.headers
    with TestClient(api_app, client=("198.51.100.11", 50000), headers={"Origin": "http://localhost:5173"}) as b:
        assert login_raw(b, "patrik", password).status_code == 200


def test_x_forwarded_for_is_not_trusted(api_app, clock, make_user):
    _, password = make_user("patrik")
    ip_limit = MAX_ATTEMPTS * 4
    with TestClient(api_app, client=("198.51.100.20", 50000), headers={"Origin": "http://localhost:5173"}) as a:
        for i in range(ip_limit):
            a.post(
                LOGIN,
                json={"username": f"user{i}", "password": bad_password()},
                headers={"X-Forwarded-For": f"203.0.113.{i}"},
            )
        resp = a.post(
            LOGIN,
            json={"username": "patrik", "password": password},
            headers={"X-Forwarded-For": "203.0.113.250"},
        )
        assert resp.status_code == 429


def test_generic_401_identical_for_unknown_wrong_password_and_inactive(
    api_client, clock, make_user
):
    make_user("patrik")
    _, inactive_password = make_user("neaktivny", active=False)
    unknown_name = "nobody"
    wrong = login_raw(api_client, "patrik", bad_password())
    unknown = login_raw(api_client, unknown_name, bad_password())
    inactive = login_raw(api_client, "neaktivny", inactive_password)  # aj spravne heslo
    for r in (wrong, unknown, inactive):
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "invalid_credentials"
        assert "set-cookie" not in r.headers
    assert wrong.content == unknown.content == inactive.content
    assert wrong.headers["content-type"] == unknown.headers["content-type"] == inactive.headers["content-type"]


@pytest.mark.parametrize("username", ["nobody", "patrik", "neaktivny"])
def test_401_message_leaks_nothing(api_client, clock, make_user, username):
    make_user("patrik")
    make_user("neaktivny", active=False)
    resp = login_raw(api_client, username, bad_password())
    text = resp.text.lower()
    for forbidden in ("neexistuje", "nenájden", "heslo je nesprávne", "účet je", "neaktív", username):
        assert forbidden not in text
