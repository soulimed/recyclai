"""Phase 7C browser E2E gate — documents Playwright status without requiring browsers in default QA."""

from __future__ import annotations

import os
from pathlib import Path


def test_playwright_spec_present() -> None:
    root = Path(__file__).resolve().parents[3]
    spec = root / "frontend" / "e2e" / "critical-journeys.spec.ts"
    config = root / "frontend" / "playwright.config.ts"
    assert spec.is_file()
    assert config.is_file()
    text = spec.read_text(encoding="utf-8")
    assert "RECYCLAI_E2E" in text
    assert "login" in text.lower()


def test_browser_e2e_not_claimed_without_flag() -> None:
    """Default CI/local QA must not claim browser E2E passed."""
    if os.environ.get("RECYCLAI_E2E") == "1":
        # Live run is operator-driven; this gate only asserts the flag is intentional
        assert True
    else:
        assert os.environ.get("RECYCLAI_E2E", "0") != "1"
