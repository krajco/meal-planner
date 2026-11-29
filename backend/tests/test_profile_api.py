"""T12: HTTP testy /profile a /profile/shopping-settings (vlastne data, validacia, no-store).

Vsetky hodnoty adresy su vymyslene a neutralne.
"""
import logging

import pytest
from sqlalchemy import func, select

from app.db.models.shopping_settings import ShoppingSettings

PROFILE = "/api/v1/profile"
SETTINGS = "/api/v1/profile/shopping-settings"


def _settings_rows(session) -> int:
    session.expire_all()
    return session.scalar(select(func.count()).select_from(ShoppingSettings))


# --------------------------------------------------------------------------- profil


def test_get_profile(logged_in_client):
    r = logged_in_client.get(PROFILE)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"display_name", "avatar_url", "updated_at"}
    assert body["display_name"] == "Patrik"
    assert body["avatar_url"] is None
    assert r.headers["cache-control"] == "no-store"


def test_patch_profile_display_name_trimmed(logged_in_client):
    r = logged_in_client.patch(PROFILE, json={"display_name": "  Nove Meno  "})
    assert r.status_code == 200
    assert r.json()["display_name"] == "Nove Meno"
    assert logged_in_client.get(PROFILE).json()["display_name"] == "Nove Meno"
    assert r.headers["cache-control"] == "no-store"
    # /auth/me odraza nove meno
    assert logged_in_client.get("/api/v1/auth/me").json()["display_name"] == "Nove Meno"


def test_patch_profile_avatar_url_set_and_clear(logged_in_client):
    url = "https://example.invalid/a.png"
    r = logged_in_client.patch(PROFILE, json={"avatar_url": url})
    assert r.status_code == 200
    assert r.json()["avatar_url"] == url
    assert r.json()["display_name"] == "Patrik"  # druhe pole nezmenene
    r = logged_in_client.patch(PROFILE, json={"avatar_url": None})
    assert r.status_code == 200
    assert r.json()["avatar_url"] is None


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"display_name": ""},
        {"display_name": "   "},
        {"display_name": "x" * 129},
        {"avatar_url": "javascript:alert(1)"},
        {"avatar_url": "ftp://example.invalid/a.png"},
        {"avatar_url": "https://example.invalid/" + "a" * 512},
        {"profile_id": 1, "display_name": "X"},
        {"user_id": 1, "display_name": "X"},
        {"display_name": "X", "unknown": 1},
    ],
)
def test_patch_profile_invalid_body_422(logged_in_client, body):
    r = logged_in_client.patch(PROFILE, json=body)
    assert r.status_code == 422
    assert logged_in_client.get(PROFILE).json()["display_name"] == "Patrik"


def test_patch_profile_display_name_128_ok(logged_in_client):
    r = logged_in_client.patch(PROFILE, json={"display_name": "x" * 128})
    assert r.status_code == 200


# ------------------------------------------------------- nakupne nastavenia: GET


def test_get_settings_defaults_without_row_and_no_write(logged_in_client, session):
    assert _settings_rows(session) == 0
    r = logged_in_client.get(SETTINGS)
    assert r.status_code == 200
    assert r.json() == {
        "street": "",
        "city": "",
        "district": "",
        "postal_code": None,
        "country_code": "SK",
        "latitude": None,
        "longitude": None,
        "delivery_notes": None,
        "purchase_mode": "delivery",
        "search_radius_km": 5.0,
        "preferred_stores": [],
        "excluded_stores": [],
        "max_stores": 3,
        "min_net_saving_for_extra_store": "2.00",
        "include_delivery_fee": True,
        "include_minimum_order_cost": True,
        "include_travel_cost": False,
        "updated_at": None,
    }
    assert r.headers["cache-control"] == "no-store"
    # opakovany GET nic nezapisal
    logged_in_client.get(SETTINGS)
    assert _settings_rows(session) == 0


# ------------------------------------------------------ nakupne nastavenia: PATCH


def test_patch_settings_upsert_and_get_roundtrip(logged_in_client, session):
    assert _settings_rows(session) == 0
    r = logged_in_client.patch(
        SETTINGS,
        json={
            "street": "Ulica 12",
            "city": "Mesto",
            "district": "Mestska cast",
            "postal_code": "  00000 ",
            "purchase_mode": "both",
            "search_radius_km": 7.5,
            "preferred_stores": ["Obchod A", "Obchod B"],
            "excluded_stores": ["Obchod C"],
            "max_stores": 2,
            "min_net_saving_for_extra_store": "2.5",
            "include_travel_cost": True,
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["street"] == "Ulica 12"  # cislo domu zostava v street nezmenene
    assert body["postal_code"] == "00000"
    assert body["min_net_saving_for_extra_store"] == "2.50"
    assert isinstance(body["min_net_saving_for_extra_store"], str)
    assert body["updated_at"] is not None
    assert body["latitude"] is None and body["longitude"] is None
    assert r.headers["cache-control"] == "no-store"
    assert _settings_rows(session) == 1
    assert logged_in_client.get(SETTINGS).json() == body
    # druhy PATCH nevytvori dalsi riadok
    logged_in_client.patch(SETTINGS, json={"city": "Mesto 2"})
    assert _settings_rows(session) == 1


def test_patch_settings_partial_keeps_other_fields(logged_in_client):
    logged_in_client.patch(
        SETTINGS,
        json={"street": "Ulica 1", "city": "Mesto", "max_stores": 2, "delivery_notes": "poznamka"},
    )
    before = logged_in_client.get(SETTINGS).json()
    r = logged_in_client.patch(SETTINGS, json={"district": "Cast"})
    assert r.status_code == 200
    after = r.json()
    assert after["district"] == "Cast"
    for key in before:
        if key not in ("district", "updated_at"):
            assert after[key] == before[key], key


def test_patch_settings_overlap_checked_against_resulting_state(logged_in_client):
    assert logged_in_client.patch(SETTINGS, json={"preferred_stores": ["Obchod A"]}).status_code == 200
    r = logged_in_client.patch(SETTINGS, json={"excluded_stores": ["obchod a"]})
    assert r.status_code == 422
    assert logged_in_client.get(SETTINGS).json()["excluded_stores"] == []


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"latitude": 48.0},
        {"longitude": 17.0},
        {"latitude": None},
        {"updated_at": "2024-01-01T00:00:00Z"},
        {"profile_id": 2},
        {"user_id": 2},
        {"city": "Mesto", "profile_id": 2},
        {"unknown_field": 1},
        {"purchase_mode": "teleport"},
        {"search_radius_km": 0.4},
        {"search_radius_km": 51},
        {"max_stores": 0},
        {"max_stores": 4},
        {"min_net_saving_for_extra_store": "-1"},
        {"min_net_saving_for_extra_store": "2.001"},
        {"min_net_saving_for_extra_store": "abc"},
        {"country_code": "sk"},
        {"country_code": "SVK"},
        {"postal_code": "1" * 17},
        {"street": "x" * 129},
        {"city": "x" * 129},
        {"district": "x" * 129},
        {"preferred_stores": ["A", "a"]},
        {"preferred_stores": ["A"], "excluded_stores": ["a"]},
        {"preferred_stores": [""]},
        {"preferred_stores": ["x" * 65]},
        {"preferred_stores": [f"S{i}" for i in range(21)]},
        {"include_delivery_fee": "maybe"},
    ],
)
def test_patch_settings_invalid_422_and_nothing_written(logged_in_client, session, body):
    r = logged_in_client.patch(SETTINGS, json=body)
    assert r.status_code == 422, r.text
    assert _settings_rows(session) == 0


@pytest.mark.parametrize(
    "body",
    [
        {"max_stores": 1},
        {"max_stores": 3},
        {"search_radius_km": 0.5},
        {"search_radius_km": 50},
        {"min_net_saving_for_extra_store": "0"},
        {"min_net_saving_for_extra_store": "2.05"},
        {"country_code": "CZ"},
        {"street": "x" * 128},
        {"postal_code": None},
        {"preferred_stores": [f"S{i}" for i in range(20)]},
        {"purchase_mode": "pickup"},
    ],
)
def test_patch_settings_boundaries_ok(logged_in_client, body):
    assert logged_in_client.patch(SETTINGS, json=body).status_code == 200


def test_decimal_is_string_and_precise(logged_in_client):
    r = logged_in_client.patch(SETTINGS, json={"min_net_saving_for_extra_store": "0.10"})
    assert r.json()["min_net_saving_for_extra_store"] == "0.10"
    assert logged_in_client.get(SETTINGS).json()["min_net_saving_for_extra_store"] == "0.10"


# ------------------------------------------------------------- delivery_notes


def test_delivery_notes_roundtrip_and_multiline(logged_in_client):
    text = "Zvonit dvakrat\nDruhe poschodie"
    r = logged_in_client.patch(SETTINGS, json={"delivery_notes": text})
    assert r.status_code == 200
    assert r.json()["delivery_notes"] == text
    assert logged_in_client.get(SETTINGS).json()["delivery_notes"] == text


def test_delivery_notes_trimmed(logged_in_client):
    r = logged_in_client.patch(SETTINGS, json={"delivery_notes": "  text  "})
    assert r.json()["delivery_notes"] == "text"


def test_delivery_notes_length_limits(logged_in_client):
    assert logged_in_client.patch(SETTINGS, json={"delivery_notes": "a" * 500}).status_code == 200
    r = logged_in_client.patch(SETTINGS, json={"delivery_notes": "b" * 501})
    assert r.status_code == 422
    assert logged_in_client.get(SETTINGS).json()["delivery_notes"] == "a" * 500


@pytest.mark.parametrize("blank", ["", "  ", " \t "])
def test_delivery_notes_blank_stored_as_null(logged_in_client, blank):
    logged_in_client.patch(SETTINGS, json={"delivery_notes": "nieco"})
    r = logged_in_client.patch(SETTINGS, json={"delivery_notes": blank})
    assert r.status_code == 200
    assert r.json()["delivery_notes"] is None
    assert logged_in_client.get(SETTINGS).json()["delivery_notes"] is None


def test_delivery_notes_null_clears_value(logged_in_client):
    logged_in_client.patch(SETTINGS, json={"delivery_notes": "nieco"})
    r = logged_in_client.patch(SETTINGS, json={"delivery_notes": None})
    assert r.status_code == 200
    assert r.json()["delivery_notes"] is None


def test_patch_other_field_keeps_delivery_notes(logged_in_client):
    logged_in_client.patch(SETTINGS, json={"delivery_notes": "nechat"})
    r = logged_in_client.patch(SETTINGS, json={"city": "Mesto"})
    assert r.json()["delivery_notes"] == "nechat"
    assert logged_in_client.get(SETTINGS).json()["delivery_notes"] == "nechat"


@pytest.mark.parametrize("ctrl", ["\x00", "\x07", "\r", "\x1b"])
def test_delivery_notes_control_chars_422(logged_in_client, ctrl):
    r = logged_in_client.patch(SETTINGS, json={"delivery_notes": f"a{ctrl}b"})
    assert r.status_code == 422


def test_delivery_notes_html_kept_as_plain_text(logged_in_client):
    text = "<b>x</b>"
    r = logged_in_client.patch(SETTINGS, json={"delivery_notes": text})
    assert r.status_code == 200
    assert r.json()["delivery_notes"] == text  # obycajny text, nie interpretovany
    assert r.headers["content-type"].startswith("application/json")


# ------------------------------------------------------------- 401 bez cookie


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("get", PROFILE, None),
        ("patch", PROFILE, {"display_name": "X"}),
        ("get", SETTINGS, None),
        ("patch", SETTINGS, {"city": "Mesto"}),
    ],
)
def test_unauthenticated_401(api_app, make_client, method, path, body):
    c = make_client(api_app)
    r = c.request(method.upper(), path, json=body)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "not_authenticated"


@pytest.mark.xfail(
    strict=True,
    reason="Znamy nalez (T7/T8): chybove odpovede 401 nemaju Cache-Control: no-store "
    "(hlavicku z dependency AppError handler zahodi); rovnaky stav ako v test_auth_api.py",
)
@pytest.mark.parametrize("path", [PROFILE, SETTINGS])
def test_unauthenticated_401_has_no_store(api_app, make_client, path):
    c = make_client(api_app)
    assert c.get(path).headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("get", PROFILE, None),
        ("patch", PROFILE, {"display_name": "X"}),
        ("get", SETTINGS, None),
        ("patch", SETTINGS, {"city": "Mesto"}),
    ],
)
def test_after_logout_401(logged_in_client, method, path, body):
    assert logged_in_client.post("/api/v1/auth/logout").status_code == 204
    r = logged_in_client.request(method.upper(), path, json=body)
    assert r.status_code == 401


def test_unauthenticated_patch_writes_nothing(api_app, make_client, make_user, session):
    make_user("patrik")
    c = make_client(api_app)
    assert c.patch(SETTINGS, json={"city": "Mesto"}).status_code == 401
    assert _settings_rows(session) == 0


# --------------------------------------------------------------------- logy


def test_address_and_notes_not_logged(logged_in_client, caplog):
    caplog.set_level(logging.DEBUG)
    street, city, notes = "Tajna ulica 77", "Tajne mesto", "tajna poznamka k dorucenie"
    r = logged_in_client.patch(
        SETTINGS, json={"street": street, "city": city, "delivery_notes": notes}
    )
    assert r.status_code == 200
    logged_in_client.get(SETTINGS)
    logged_in_client.patch(SETTINGS, json={"delivery_notes": "b" * 501})  # chyba validacie
    text = "\n".join(
        record.getMessage() + " " + str(getattr(record, "__dict__", {})) for record in caplog.records
    )
    for secret in (street, city, notes):
        assert secret not in text
