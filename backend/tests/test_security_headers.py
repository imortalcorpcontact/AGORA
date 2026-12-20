from fastapi.testclient import TestClient

from agora_api.main import app


def test_security_headers_are_present() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["permissions-policy"] == "camera=(), geolocation=(), microphone=(self)"


def test_api_responses_are_not_cached() -> None:
    response = TestClient(app).get("/api/v1/")
    assert response.headers["cache-control"] == "no-store"
