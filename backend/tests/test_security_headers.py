from fastapi.testclient import TestClient

from agora_api.main import app


def test_api_responses_include_security_headers() -> None:
    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["x-permitted-cross-domain-policies"] == "none"
    assert response.headers["permissions-policy"] == "camera=(), geolocation=()"
    assert response.headers["content-security-policy"] == (
        "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    )
