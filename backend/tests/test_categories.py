from fastapi.testclient import TestClient

from agora_api.main import app

client = TestClient(app)


def test_directory_categories_include_school_and_higher_education() -> None:
    response = client.get("/api/v1/directory/categories")
    assert response.status_code == 200
    categories = {item["slug"]: item for item in response.json()["categories"]}
    assert "Mathématiques" in categories["scolaire"]["subcategories"]
    assert "Droit" in categories["etudes-superieures"]["subcategories"]
