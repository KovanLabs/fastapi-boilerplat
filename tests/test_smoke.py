def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["docs"] == "/docs"


def test_health_endpoint_returns_payload(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert "overall_status" in body
    assert "checks" in body


def test_auth_provider_endpoint(client):
    response = client.get("/api/v1/auth/provider")
    assert response.status_code == 200
    body = response.json()
    assert body["auth_provider"] in {"custom_jwt", "api_key", "entra"}
