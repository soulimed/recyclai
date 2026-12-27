"""External component database provider stub."""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.config import Settings
from app.modules.identification.providers.base_provider import ProviderResponse


class ComponentDatabaseProvider:
    name = "component_database"

    def __init__(self, settings: Settings) -> None:
        self.api_key = getattr(settings, "component_db_api_key", "") or ""

    def search(
        self,
        *,
        manufacturer: str | None,
        part_number: str | None,
        markings: str | None,
        category: str | None,
    ) -> ProviderResponse:
        if not self.api_key:
            return ProviderResponse(
                provider_name=self.name,
                status="disabled",
                candidates=[],
                message="Component database API key not configured.",
                retrieval_date=datetime.now(timezone.utc).isoformat(),
            )
        return ProviderResponse(
            provider_name=self.name,
            status="not_implemented",
            candidates=[],
            message="Component DB adapter reserved; no fabricated results returned.",
            retrieval_date=datetime.now(timezone.utc).isoformat(),
        )
