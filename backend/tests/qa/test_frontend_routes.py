"""Frontend route inventory check (no browser driver in Phase 7A)."""

from __future__ import annotations

from pathlib import Path

REQUIRED_ROUTES = [
    "/",
    "/login",
    "/analysis/new",
    "/upload/image",
    "/upload/bom",
    "/bom",
    "/components",
    "/components/search",
    "/vision",
    "/materials",
    "/reports",
    "/assistant",
    "/knowledge",
    "/settings",
]


def test_app_tsx_declares_critical_routes() -> None:
    app = Path(__file__).resolve().parents[3] / "frontend" / "src" / "App.tsx"
    assert app.is_file(), "frontend/src/App.tsx missing"
    text = app.read_text(encoding="utf-8")
    for route in REQUIRED_ROUTES:
        if route == "/":
            assert 'index element' in text or 'path="/"' in text or "<Route index" in text
            continue
        # path="foo" or path="/foo"
        needle = route.lstrip("/")
        assert needle in text, f"Route segment '{needle}' not found in App.tsx"


def test_layout_nav_includes_assistant_and_reports() -> None:
    layout = Path(__file__).resolve().parents[3] / "frontend" / "src" / "components" / "Layout.tsx"
    text = layout.read_text(encoding="utf-8")
    assert "/assistant" in text
    assert "/reports" in text
    assert "/materials" in text
    assert "/vision" in text


def test_results_viewer_settings_pages_exist() -> None:
    """Phase 7D wired Results/PCB Viewer/Settings to existing APIs (no longer empty stubs)."""
    root = Path(__file__).resolve().parents[3] / "frontend" / "src" / "pages"
    for name in ("ResultsPage.tsx", "PcbViewerPage.tsx", "SettingsPage.tsx"):
        path = root / name
        assert path.is_file(), f"missing {name}"
        text = path.read_text(encoding="utf-8")
        assert "PageShell" in text
        assert "apiFetch" in text or "fetchHealth" in text or "useAuth" in text
