"""Phase 1A ingestion and upload API tests."""

from __future__ import annotations

from io import BytesIO

from fastapi.testclient import TestClient


def _upload(
    client: TestClient,
    analysis_id: str,
    *,
    filename: str,
    content: bytes,
    content_type: str,
):
    return client.post(
        "/api/v1/uploads",
        data={"analysis_id": analysis_id},
        files={"file": (filename, BytesIO(content), content_type)},
    )


def test_create_analysis(client: TestClient) -> None:
    response = client.post("/api/v1/analyses", json={"title": "Board A", "input_type": "bom"})
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Board A"
    assert body["file_count"] == 0


def test_upload_png(client: TestClient, analysis_id: str, sample_png_bytes: bytes) -> None:
    response = _upload(
        client,
        analysis_id,
        filename="board.png",
        content=sample_png_bytes,
        content_type="image/png",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["file_kind"] == "pcb_image"
    assert body["status"] == "completed"
    assert body["sha256"]
    assert body["extracted_metadata"]["image_width"] == 32
    assert body["extracted_metadata"]["extractor"] == "pillow"


def test_upload_csv_bom(client: TestClient, analysis_id: str, sample_csv_bytes: bytes) -> None:
    response = _upload(
        client,
        analysis_id,
        filename="bom.csv",
        content=sample_csv_bytes,
        content_type="text/csv",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["file_kind"] == "csv_bom"
    assert body["extracted_metadata"]["row_count"] == 2
    assert "LM7805" in (body["extracted_metadata"]["text_preview"] or "")


def test_upload_xlsx_bom(client: TestClient, analysis_id: str, sample_xlsx_bytes: bytes) -> None:
    response = _upload(
        client,
        analysis_id,
        filename="bom.xlsx",
        content=sample_xlsx_bytes,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["file_kind"] == "excel_bom"
    assert body["extracted_metadata"]["row_count"] == 2
    assert body["extracted_metadata"]["extractor"] == "openpyxl"


def test_upload_pdf(client: TestClient, analysis_id: str, sample_pdf_bytes: bytes) -> None:
    response = _upload(
        client,
        analysis_id,
        filename="datasheet.pdf",
        content=sample_pdf_bytes,
        content_type="application/pdf",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["file_kind"] == "pdf"
    assert body["extracted_metadata"]["page_count"] == 1
    assert body["extracted_metadata"]["ocr_required"] is False
    assert "LM7805" in (body["extracted_metadata"]["text_preview"] or "")


def test_component_reference(client: TestClient, analysis_id: str) -> None:
    response = client.post(
        "/api/v1/uploads/component-reference",
        json={"analysis_id": analysis_id, "reference": "  stm32f103c8t6  "},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["file_kind"] == "component_ref"
    assert body["extracted_metadata"]["normalized_reference"] == "STM32F103C8T6"


def test_invalid_extension(client: TestClient, analysis_id: str) -> None:
    response = _upload(
        client,
        analysis_id,
        filename="malware.exe",
        content=b"MZ fake",
        content_type="application/octet-stream",
    )
    assert response.status_code == 400
    assert "extension" in response.json()["detail"].lower()


def test_invalid_mime_mismatch(client: TestClient, analysis_id: str, sample_png_bytes: bytes) -> None:
    response = _upload(
        client,
        analysis_id,
        filename="fake.pdf",
        content=sample_png_bytes,
        content_type="application/pdf",
    )
    assert response.status_code == 400


def test_empty_file(client: TestClient, analysis_id: str) -> None:
    response = _upload(
        client,
        analysis_id,
        filename="empty.csv",
        content=b"",
        content_type="text/csv",
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_oversized_file(client: TestClient, analysis_id: str) -> None:
    # MAX_UPLOAD_SIZE_MB=1 in test fixture
    huge = b"a" * (1024 * 1024 + 10)
    # Give it a valid CSV-looking header so we fail on size not kind
    content = b"col1,col2\n" + huge
    response = _upload(
        client,
        analysis_id,
        filename="big.csv",
        content=content,
        content_type="text/csv",
    )
    assert response.status_code == 400
    assert "maximum size" in response.json()["detail"].lower()


def test_duplicate_upload(
    client: TestClient,
    analysis_id: str,
    sample_csv_bytes: bytes,
) -> None:
    first = _upload(
        client,
        analysis_id,
        filename="bom.csv",
        content=sample_csv_bytes,
        content_type="text/csv",
    )
    assert first.status_code == 201
    second = _upload(
        client,
        analysis_id,
        filename="bom-copy.csv",
        content=sample_csv_bytes,
        content_type="text/csv",
    )
    assert second.status_code == 201
    body = second.json()
    assert body["status"] == "duplicate"
    assert body["duplicate_of_id"] == first.json()["id"]


def test_list_and_get_and_delete(
    client: TestClient,
    analysis_id: str,
    sample_png_bytes: bytes,
) -> None:
    created = _upload(
        client,
        analysis_id,
        filename="board.png",
        content=sample_png_bytes,
        content_type="image/png",
    ).json()
    file_id = created["id"]

    listed = client.get("/api/v1/uploads", params={"analysis_id": analysis_id})
    assert listed.status_code == 200
    assert any(item["id"] == file_id for item in listed.json())

    analysis_files = client.get(f"/api/v1/analyses/{analysis_id}/files")
    assert analysis_files.status_code == 200
    assert len(analysis_files.json()) >= 1

    detail = client.get(f"/api/v1/uploads/{file_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == file_id

    deleted = client.delete(f"/api/v1/uploads/{file_id}")
    assert deleted.status_code == 204
    missing = client.get(f"/api/v1/uploads/{file_id}")
    assert missing.status_code == 404


def test_analysis_not_found_upload(client: TestClient, sample_csv_bytes: bytes) -> None:
    fake_id = "00000000-0000-4000-8000-000000000099"
    response = _upload(
        client,
        fake_id,
        filename="bom.csv",
        content=sample_csv_bytes,
        content_type="text/csv",
    )
    assert response.status_code == 404


def test_multiple_files_on_analysis(
    client: TestClient,
    analysis_id: str,
    sample_png_bytes: bytes,
    sample_csv_bytes: bytes,
    sample_pdf_bytes: bytes,
) -> None:
    assert (
        _upload(
            client, analysis_id, filename="a.png", content=sample_png_bytes, content_type="image/png"
        ).status_code
        == 201
    )
    assert (
        _upload(
            client, analysis_id, filename="b.csv", content=sample_csv_bytes, content_type="text/csv"
        ).status_code
        == 201
    )
    assert (
        _upload(
            client,
            analysis_id,
            filename="c.pdf",
            content=sample_pdf_bytes,
            content_type="application/pdf",
        ).status_code
        == 201
    )
    analysis = client.get(f"/api/v1/analyses/{analysis_id}")
    assert analysis.status_code == 200
    assert analysis.json()["file_count"] == 3
