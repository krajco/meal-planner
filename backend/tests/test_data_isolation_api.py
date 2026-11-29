"""T12: izolacia dat medzi pouzivatelmi. Vlastnik je vzdy zo session, nikdy z klientom dodaneho ID.

Kazdy test najprv overi, ze B data naozaj ma (a ze ID B sa lisi od ID A), takze by zlyhal,
keby router pouzil klientom dodane ID. Vsetky hodnoty su vymyslene a neutralne.
"""
import logging
import secrets

import pytest
from sqlalchemy import select

from app.db.models.profile import Profile
from app.db.models.shopping_settings import ShoppingSettings
from app.services.seed_service import AddressDefaults, create_account

PROFILE = "/api/v1/profile"
SETTINGS = "/api/v1/profile/shopping-settings"

A_DATA = {
    "street": "Ulica 1",
    "city": "Mesto A",
    "district": "Cast A",
    "delivery_notes": "poznamka-A",
    "preferred_stores": ["Obchod A"],
    "max_stores": 1,
}
B_DATA = {
    "street": "Ulica 2",
    "city": "Mesto B",
    "district": "Cast B",
    "delivery_notes": "poznamka-B",
    "preferred_stores": ["Obchod B"],
    "max_stores": 2,
}
B_MARKERS = ("Ulica 2", "Mesto B", "Cast B", "poznamka-B", "Obchod B", "Partnerka-B")


@pytest.fixture
def duo(api_app, make_client, two_users, login, session):
    """A = patrik, B = partnerka; kazdy ma vlastny klient, profil aj nastavenia (cez API)."""
    (user_a, pw_a), (user_b, pw_b) = two_users["patrik"], two_users["partnerka"]
    a = make_client(api_app)
    b = make_client(api_app)
    assert login(a, "patrik", pw_a).status_code == 200
    assert login(b, "partnerka", pw_b).status_code == 200
    assert a.patch(SETTINGS, json=A_DATA).status_code == 200
    assert b.patch(SETTINGS, json=B_DATA).status_code == 200
    assert b.patch(PROFILE, json={"display_name": "Partnerka-B"}).status_code == 200
    session.expire_all()
    prof_a = session.scalar(select(Profile).where(Profile.user_id == user_a.id))
    prof_b = session.scalar(select(Profile).where(Profile.user_id == user_b.id))
    assert user_a.id != user_b.id and prof_a.id != prof_b.id
    return {
        "a": a, "b": b, "user_a": user_a, "user_b": user_b, "prof_a": prof_a, "prof_b": prof_b,
        "pw_a": pw_a, "pw_b": pw_b,
    }


def _row(session, profile_id):
    session.expire_all()
    return session.scalar(select(ShoppingSettings).where(ShoppingSettings.profile_id == profile_id))


def _profile(session, profile_id):
    session.expire_all()
    return session.get(Profile, profile_id)


def _assert_no_b(text: str):
    for marker in B_MARKERS:
        assert marker not in text, marker


def test_precondition_b_really_has_data(duo):
    """B ma vlastne data, ktore sa lisia od A (inak by dalsie testy nic nedokazovali)."""
    sb = duo["b"].get(SETTINGS).json()
    assert sb["street"] == "Ulica 2" and sb["delivery_notes"] == "poznamka-B"
    assert duo["b"].get(PROFILE).json()["display_name"] == "Partnerka-B"


def test_a_sees_only_own_data(duo):
    a = duo["a"]
    sa = a.get(SETTINGS)
    assert sa.status_code == 200
    assert sa.json()["street"] == "Ulica 1"
    assert sa.json()["delivery_notes"] == "poznamka-A"
    _assert_no_b(sa.text)
    pa = a.get(PROFILE)
    assert pa.json()["display_name"] == "Patrik"
    _assert_no_b(pa.text)
    _assert_no_b(a.get("/api/v1/auth/me").text)


@pytest.mark.parametrize("param", ["profile_id", "user_id"])
def test_query_id_of_b_is_ignored_on_get(duo, param):
    for path in (PROFILE, SETTINGS):
        for b_id in (duo["user_b"].id, duo["prof_b"].id):
            r = duo["a"].get(path, params={param: b_id})
            assert r.status_code in (200, 400, 422)
            _assert_no_b(r.text)
            if r.status_code == 200:
                expected = "Patrik" if path == PROFILE else "Ulica 1"
                assert expected in r.text


@pytest.mark.parametrize("param", ["profile_id", "user_id"])
def test_query_id_of_b_does_not_redirect_patch(duo, session, param):
    b_before = _row(session, duo["prof_b"].id).street
    for b_id in (duo["user_b"].id, duo["prof_b"].id):
        r = duo["a"].patch(SETTINGS, params={param: b_id}, json={"street": "Ulica 99"})
        assert r.status_code in (200, 422)
        r = duo["a"].patch(PROFILE, params={param: b_id}, json={"display_name": "Zmena-A"})
        assert r.status_code in (200, 422)
    assert _row(session, duo["prof_b"].id).street == b_before == "Ulica 2"
    assert _profile(session, duo["prof_b"].id).display_name == "Partnerka-B"
    # zmena dopadla na A
    assert _row(session, duo["prof_a"].id).street == "Ulica 99"
    assert _profile(session, duo["prof_a"].id).display_name == "Zmena-A"


@pytest.mark.parametrize("key", ["profile_id", "user_id"])
def test_body_id_of_b_rejected_and_nothing_changes(duo, session, key):
    for b_id in (duo["user_b"].id, duo["prof_b"].id):
        r1 = duo["a"].patch(SETTINGS, json={key: b_id, "street": "Hacknute"})
        r2 = duo["a"].patch(PROFILE, json={key: b_id, "display_name": "Hacknute"})
        assert r1.status_code == 422 and r2.status_code == 422
    assert _row(session, duo["prof_b"].id).street == "Ulica 2"
    assert _row(session, duo["prof_a"].id).street == "Ulica 1"
    assert _profile(session, duo["prof_b"].id).display_name == "Partnerka-B"
    assert _profile(session, duo["prof_a"].id).display_name == "Patrik"


def test_id_in_path_not_routable(duo):
    for ident in (duo["user_b"].id, duo["prof_b"].id):
        for suffix in ("", "/shopping-settings"):
            for method in ("get", "patch"):
                r = getattr(duo["a"], method)(f"{PROFILE}/{ident}{suffix}", **(
                    {"json": {"city": "X"}} if method == "patch" else {}))
                assert r.status_code in (404, 405)
                _assert_no_b(r.text)


def test_patch_by_a_changes_only_a_verified_in_db_and_via_b(duo, session):
    b_state = duo["b"].get(SETTINGS).json()
    b_profile = duo["b"].get(PROFILE).json()
    r = duo["a"].patch(
        SETTINGS, json={"street": "Ulica 50", "delivery_notes": None, "max_stores": 3}
    )
    assert r.status_code == 200
    assert duo["a"].patch(PROFILE, json={"display_name": "Nove-A"}).status_code == 200
    # priamo v DB
    row_a, row_b = _row(session, duo["prof_a"].id), _row(session, duo["prof_b"].id)
    assert row_a.street == "Ulica 50" and row_a.delivery_notes is None
    assert row_b.street == "Ulica 2" and row_b.delivery_notes == "poznamka-B"
    assert row_b.max_stores == 2
    assert _profile(session, duo["prof_b"].id).display_name == "Partnerka-B"
    # cez session B
    assert duo["b"].get(SETTINGS).json() == b_state
    assert duo["b"].get(PROFILE).json() == b_profile


def test_patch_by_b_changes_only_b(duo, session):
    a_state = duo["a"].get(SETTINGS).json()
    assert duo["b"].patch(SETTINGS, json={"delivery_notes": "nova-B", "city": "Mesto B2"}).status_code == 200
    assert duo["a"].get(SETTINGS).json() == a_state
    assert _row(session, duo["prof_a"].id).delivery_notes == "poznamka-A"


def test_first_patch_creates_row_only_for_caller(api_app, make_client, two_users, login, session):
    """Partnerka bez riadku; PATCH od patrika nevytvori riadok partnerke ani nezmeni jej GET."""
    (_, pw_a), (user_b, pw_b) = two_users["patrik"], two_users["partnerka"]
    a, b = make_client(api_app), make_client(api_app)
    login(a, "patrik", pw_a)
    login(b, "partnerka", pw_b)
    assert a.patch(SETTINGS, json={"street": "Ulica 1", "delivery_notes": "poznamka-A"}).status_code == 200
    prof_b = session.scalar(select(Profile).where(Profile.user_id == user_b.id))
    assert _row(session, prof_b.id) is None
    r = b.get(SETTINGS)
    assert r.json()["street"] == "" and r.json()["delivery_notes"] is None
    assert r.json()["updated_at"] is None
    assert "Ulica 1" not in r.text and "poznamka-A" not in r.text


def test_foreign_origin_headers_and_user_headers_give_no_access(duo):
    a = duo["a"]
    headers = {
        "Origin": "http://evil.invalid",
        "X-User-Id": str(duo["user_b"].id),
        "X-Profile-Id": str(duo["prof_b"].id),
        "X-Forwarded-User": "partnerka",
    }
    r = a.get(SETTINGS, headers=headers)
    assert r.status_code == 200 and r.json()["street"] == "Ulica 1"
    _assert_no_b(r.text)
    r = a.patch(SETTINGS, headers=headers, json={"street": "Ulica 77"})
    assert r.status_code == 403
    assert duo["b"].get(SETTINGS).json()["street"] == "Ulica 2"
    assert a.get(SETTINGS).json()["street"] == "Ulica 1"


def test_tampered_or_foreign_cookie_values_give_no_access(duo, api_app, make_client):
    name = "mp_session"
    token_b = duo["b"].cookies.get(name)
    assert token_b
    c = make_client(api_app)
    for bad in (token_b[:-1] + ("A" if token_b[-1] != "A" else "B"), token_b.upper(), "partnerka",
                str(duo["user_b"].id), ""):
        c.cookies.clear()
        c.cookies.set(name, bad, path="/api/v1")
        assert c.get(SETTINGS).status_code == 401
        assert c.get(PROFILE).status_code == 401
    # cookie A zostava pouzitelna iba pre A
    assert duo["a"].get(PROFILE).json()["display_name"] == "Patrik"


def test_logout_of_a_does_not_end_b_session(duo, session):
    assert duo["a"].post("/api/v1/auth/logout").status_code == 204
    assert duo["a"].get(SETTINGS).status_code == 401
    r = duo["b"].get(SETTINGS)
    assert r.status_code == 200 and r.json()["street"] == "Ulica 2"
    assert duo["b"].get(PROFILE).status_code == 200


def test_deleted_session_rows_deny_access(duo, session):
    from app.db.models.user_session import UserSession

    session.expire_all()
    for s in session.scalars(select(UserSession).where(UserSession.user_id == duo["user_a"].id)).all():
        session.delete(s)
    session.commit()
    assert duo["a"].get(SETTINGS).status_code == 401
    assert duo["a"].get(PROFILE).status_code == 401
    assert duo["a"].patch(SETTINGS, json={"street": "Ulica 5"}).status_code == 401
    assert duo["b"].get(SETTINGS).status_code == 200  # B nedotknute
    assert _row(session, duo["prof_a"].id).street == "Ulica 1"


def test_relogin_as_b_in_a_client_switches_owner_cleanly(duo, login):
    """Prihlasenie ako B v klientovi A nesmie ponechat data A ani ich pomiesat."""
    r = login(duo["a"], "partnerka", duo["pw_b"])
    assert r.status_code == 200
    s = duo["a"].get(SETTINGS)
    assert s.json()["street"] == "Ulica 2"
    assert "Ulica 1" not in s.text and "poznamka-A" not in s.text


def test_isolation_responses_not_logged(duo, caplog):
    caplog.set_level(logging.DEBUG)
    duo["a"].get(SETTINGS)
    duo["a"].patch(SETTINGS, json={"delivery_notes": "tajna-A-poznamka", "street": "Tajna 5"})
    duo["b"].get(SETTINGS)
    text = "\n".join(r.getMessage() for r in caplog.records)
    for secret in ("tajna-A-poznamka", "Tajna 5", "poznamka-B", "Ulica 2", "Mesto B"):
        assert secret not in text


# --------------------------------------------------------------- seedovany scenar


def _seed(session, address: AddressDefaults | None):
    pw_p, pw_q = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
    assert create_account(session, "patrik", pw_p, address).value == "created"
    assert create_account(session, "partnerka", pw_q, address).value == "created"
    session.commit()
    return pw_p, pw_q


def test_seeded_settings_visible_only_to_patrik(api_app, make_client, login, session):
    addr = AddressDefaults(street="Testovacia ulica 3", city="Testovacie mesto", district="Testovacia cast")
    pw_p, pw_q = _seed(session, addr)
    p, q = make_client(api_app), make_client(api_app)
    assert login(p, "patrik", pw_p).status_code == 200
    assert login(q, "partnerka", pw_q).status_code == 200

    rp = p.get(SETTINGS)
    assert rp.status_code == 200
    body = rp.json()
    assert (body["street"], body["city"], body["district"]) == (
        "Testovacia ulica 3", "Testovacie mesto", "Testovacia cast",
    )
    assert body["purchase_mode"] == "delivery"
    assert body["preferred_stores"] == ["Tesco", "BILLA", "Lidl", "Wolt"]
    assert body["excluded_stores"] == ["Kaufland"]
    assert body["min_net_saving_for_extra_store"] == "2.00"
    assert body["delivery_notes"] is None and body["latitude"] is None

    rq = q.get(SETTINGS)
    assert rq.status_code == 200
    for v in ("Testovacia ulica 3", "Testovacie mesto", "Testovacia cast", "Tesco", "Kaufland"):
        assert v not in rq.text
    assert rq.json()["street"] == "" and rq.json()["preferred_stores"] == []
    assert rq.json()["updated_at"] is None

    # partnerka s ID patrika v query/tele nedostane jeho data ani ich nezmeni
    patrik_user = session.scalar(select(Profile).where(Profile.display_name == "Patrik"))
    r = q.get(SETTINGS, params={"profile_id": patrik_user.id, "user_id": patrik_user.user_id})
    assert "Testovacia" not in r.text
    r = q.patch(SETTINGS, json={"profile_id": patrik_user.id, "street": "X"})
    assert r.status_code == 422
    session.expire_all()
    assert _row(session, patrik_user.id).street == "Testovacia ulica 3"


def test_partnerka_patch_does_not_touch_seeded_patrik(api_app, make_client, login, session):
    addr = AddressDefaults(street="Testovacia ulica 3", city="Testovacie mesto", district="Testovacia cast")
    pw_p, pw_q = _seed(session, addr)
    p, q = make_client(api_app), make_client(api_app)
    login(p, "patrik", pw_p)
    login(q, "partnerka", pw_q)
    before = p.get(SETTINGS).json()
    assert q.patch(SETTINGS, json={"street": "Ulica 8", "delivery_notes": "poznamka-Q"}).status_code == 200
    assert p.get(SETTINGS).json() == before
    assert q.get(SETTINGS).json()["street"] == "Ulica 8"


def test_seed_without_address_gives_empty_fields_via_api(api_app, make_client, login, session):
    pw_p, _ = _seed(session, None)
    p = make_client(api_app)
    assert login(p, "patrik", pw_p).status_code == 200
    r = p.get(SETTINGS)
    assert r.status_code == 200
    body = r.json()
    assert body["street"] == "" and body["city"] == "" and body["district"] == ""
    assert body["country_code"] == "SK"
    assert body["preferred_stores"] == ["Tesco", "BILLA", "Lidl", "Wolt"]
    assert body["delivery_notes"] is None
