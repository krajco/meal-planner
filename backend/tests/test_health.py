def test_health_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/json")


def test_health_shape(client):
    assert client.get("/health").json() == {"status": "ok", "app_env": "test"}


def test_health_has_no_secrets(client, settings):
    body = client.get("/health").text
    assert settings.secret_key not in body
    assert settings.database_url not in body
    for word in ("secret", "password", "api_key", "database"):
        assert word not in body.lower()
