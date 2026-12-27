"""Module registry API tests."""

from fastapi.testclient import TestClient


def test_list_modules(client: TestClient) -> None:
    response = client.get("/api/v1/modules")
    assert response.status_code == 200
    body = response.json()
    assert "modules" in body
    assert len(body["modules"]) == 10
    by_name = {item["module"]: item for item in body["modules"]}
    assert by_name["ingestion"]["status"] == "active"
    assert by_name["ingestion"]["phase"] == "1a"
    assert by_name["crm_srm"]["status"] == "active"
    assert by_name["crm_srm"]["phase"] == "1b"
    assert by_name["identification"]["status"] == "active"
    assert by_name["identification"]["phase"] == "2"
    assert by_name["composition"]["status"] == "active"
    assert by_name["composition"]["phase"] == "2"
    assert by_name["reporting"]["status"] == "active"
    assert by_name["reporting"]["phase"] == "6a"
    assert by_name["vision"]["status"] == "active"
    assert by_name["vision"]["phase"] == "4b"
    assert by_name["mass_estimation"]["status"] == "active"
    assert by_name["mass_estimation"]["phase"] == "5"
    assert by_name["agent"]["status"] == "active"
    assert by_name["agent"]["phase"] == "6b"
