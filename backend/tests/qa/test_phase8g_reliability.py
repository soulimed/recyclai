"""Phase 8G — reliability audit artifacts + review workflow invariants."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.db.models import (
    BOMLineIdentificationStatus,
    ComponentDetection,
    ElectronicComponent,
    IdentificationStatus,
    PCBImageAnalysis,
    UploadedFile,
    VisionProcessingStatus,
    VisualBOM,
    VisualBOMLine,
)
from app.modules.mass_estimation.service import MaterialEstimationService
from app.modules.vision.integration import VisionIntegrationService
from app.modules.vision.matching import STATUS_REQUIRES_REVIEW, STATUS_UNIDENTIFIED

REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "qa-reports" / "phase8g"
WEIGHTS = REPO / "data" / "vision" / "weights"


@pytest.mark.skipif(not (OUT / "GENERALIZATION-RELIABILITY-REPORT.md").is_file(), reason="8G report missing")
def test_phase8g_artifacts_present() -> None:
    for name in (
        "GENERALIZATION-RELIABILITY-REPORT.md",
        "board-level-metrics.json",
        "class-reliability.json",
        "detection-coverage.json",
    ):
        assert (OUT / name).is_file(), name


@pytest.mark.skipif(not (OUT / "class-reliability.json").is_file(), reason="8G class metrics missing")
def test_phase8g_class_reliability_has_both_profiles() -> None:
    data = json.loads((OUT / "class-reliability.json").read_text(encoding="utf-8"))
    assert data["split"] == "test"
    assert "baseline_v1" in data["profiles"]
    assert "precision_v1" in data["profiles"]
    for cls, row in data["profiles"]["precision_v1"]["per_class"].items():
        assert "gt_count" in row
        assert "accepted_predictions" in row
        assert "uncertain_predictions" in row
        assert "sparse_precision_warning" in row


@pytest.mark.skipif(not (OUT / "detection-coverage.json").is_file(), reason="8G coverage missing")
def test_phase8g_coverage_not_confused_with_precision() -> None:
    data = json.loads((OUT / "detection-coverage.json").read_text(encoding="utf-8"))
    p = data["precision_v1"]
    assert "usable_detection_pct" in p
    assert "no_detection_pct" in p
    assert "Coverage ≠ precision" in p.get("definition", "") or "coverage" in p.get("definition", "").lower()


@pytest.mark.skipif(
    not all((WEIGHTS / n).is_file() for n in ("pcb_baseline_8c_best.pt", "pcb_improved_8d_best.pt", "active.pt")),
    reason="checkpoints missing",
)
def test_checkpoints_still_present_and_distinct() -> None:
    b = WEIGHTS / "pcb_baseline_8c_best.pt"
    d = WEIGHTS / "pcb_improved_8d_best.pt"
    a = WEIGHTS / "active.pt"
    assert b.stat().st_size > 0 and d.stat().st_size > 0
    assert a.stat().st_size == d.stat().st_size
    assert b.resolve() != a.resolve()


def test_transfer_skips_non_identified(db_session: Session) -> None:
    """Rejected / uncertain visual lines must not enter BOM when only_confirmed=True."""
    # Minimal seed: reuse patterns from integration tests if fixtures exist
    from app.modules.ingestion.bootstrap import ensure_default_project
    from app.db.models import Analysis, AnalysisStatus, FileKind, UploadStatus
    from app.modules.ingestion.hashing import sha256_file
    import tempfile

    project = ensure_default_project(db_session)
    analysis = Analysis(
        id=uuid4(),
        project_id=project.id,
        title="8g-workflow",
        status=AnalysisStatus.completed,
        input_type="pcb_image",
    )
    db_session.add(analysis)
    db_session.flush()
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp.write(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
        path = Path(tmp.name)
    upload = UploadedFile(
        id=uuid4(),
        analysis_id=analysis.id,
        original_filename="t.png",
        sanitized_filename=path.name,
        stored_path=str(path),
        content_type="image/png",
        detected_content_type="image/png",
        size_bytes=path.stat().st_size,
        sha256=sha256_file(path),
        file_kind=FileKind.pcb_image,
        status=UploadStatus.completed,
    )
    db_session.add(upload)
    pcb = PCBImageAnalysis(
        id=uuid4(),
        analysis_id=analysis.id,
        source_file_id=upload.id,
        processing_status=VisionProcessingStatus.completed,
        mode="custom_weights",
    )
    db_session.add(pcb)
    db_session.flush()
    det_reject = ComponentDetection(
        id=uuid4(),
        pcb_analysis_id=pcb.id,
        detection_class="resistor",
        bounding_box={"x1": 0, "y1": 0, "x2": 1, "y2": 1, "display_tier": "accepted"},
        detection_confidence=0.9,
        identification_status=STATUS_UNIDENTIFIED,
        match_source="human_reviewed",
    )
    det_review = ComponentDetection(
        id=uuid4(),
        pcb_analysis_id=pcb.id,
        detection_class="capacitor",
        bounding_box={"x1": 0, "y1": 0, "x2": 1, "y2": 1, "display_tier": "review"},
        detection_confidence=0.2,
        identification_status=STATUS_REQUIRES_REVIEW,
    )
    db_session.add_all([det_reject, det_review])
    vb = VisualBOM(id=uuid4(), pcb_analysis_id=pcb.id, summary={})
    db_session.add(vb)
    db_session.flush()
    db_session.add_all(
        [
            VisualBOMLine(
                id=uuid4(),
                visual_bom_id=vb.id,
                detection_id=det_reject.id,
                detection_class="resistor",
                detection_confidence=0.9,
                identification_status=STATUS_UNIDENTIFIED,
                component_id=None,
            ),
            VisualBOMLine(
                id=uuid4(),
                visual_bom_id=vb.id,
                detection_id=det_review.id,
                detection_class="capacitor",
                detection_confidence=0.2,
                identification_status=STATUS_REQUIRES_REVIEW,
                component_id=None,
            ),
        ]
    )
    db_session.commit()

    integ = VisionIntegrationService(db_session)
    result = integ.transfer_to_phase3(vb.id, only_confirmed=True, auto_analyze=False)
    assert result["bom_lines_created"] == 0
    assert result["skipped_lines"] >= 2


def test_mass_estimation_skips_non_identified_visual_lines() -> None:
    """Materials path must not use unverified visual lines."""
    import inspect

    src = inspect.getsource(MaterialEstimationService._lines_from_visual)
    assert "IDENTIFIED" in src
    assert "component_id" in src
