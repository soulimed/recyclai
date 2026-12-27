"""Module boundary stubs exist and report Phase 0 status."""

from app.modules import (
    agent,
    composition,
    crm_srm,
    documents,
    identification,
    ingestion,
    mass_estimation,
    recycling,
    reporting,
    vision,
)


def test_module_boundaries() -> None:
    recycling_status = recycling.module_status()
    assert recycling_status["status"] == "stub"
    assert recycling_status["phase"] == "0"

    documents_status = documents.module_status()
    assert documents_status["module"] == "documents"
    assert documents_status["status"] == "active"
    assert documents_status["phase"] == "8b"

    agent_status = agent.module_status()
    assert agent_status["module"] == "agent"
    assert agent_status["status"] == "active"
    assert agent_status["phase"] == "6b"

    ingestion_status = ingestion.module_status()
    assert ingestion_status["module"] == "ingestion"
    assert ingestion_status["status"] == "active"
    assert ingestion_status["phase"] == "1a"

    crm_status = crm_srm.module_status()
    assert crm_status["module"] == "crm_srm"
    assert crm_status["status"] == "active"
    assert crm_status["phase"] == "1b"

    identification_status = identification.module_status()
    assert identification_status["status"] == "active"
    assert identification_status["phase"] == "2"

    composition_status = composition.module_status()
    assert composition_status["status"] == "active"
    assert composition_status["phase"] == "2"

    reporting_status = reporting.module_status()
    assert reporting_status["status"] == "active"
    assert reporting_status["phase"] == "6a"

    vision_status = vision.module_status()
    assert vision_status["status"] == "active"
    assert vision_status["phase"] == "4b"

    estimation_status = mass_estimation.module_status()
    assert estimation_status["module"] == "mass_estimation"
    assert estimation_status["status"] == "active"
    assert estimation_status["phase"] == "5"
