"""Project API tests — Phase 7B persistence."""

from fastapi.testclient import TestClient


def test_list_projects_includes_workspace(client: TestClient) -> None:
    response = client.get("/api/v1/projects")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert len(body) >= 1
    assert "name" in body[0]


def test_create_project_persists(client: TestClient) -> None:
    response = client.post(
        "/api/v1/projects",
        json={"name": "Demo PCB", "description": "Phase 7B project"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Demo PCB"
    assert body["description"] == "Phase 7B project"
    assert body["id"]
