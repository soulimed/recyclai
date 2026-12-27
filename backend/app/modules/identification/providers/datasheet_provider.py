"""Datasheet retrieval provider stub."""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.config import Settings
from app.modules.identification.providers.base_provider import ProviderResponse


class DatasheetProvider:
    name = "datasheet_provider"

    def __init__(self, settings: Settings) -> None:
        self.api_key = getattr(settings, "datasheet_api_key", "") or ""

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
                message="Datasheet provider not configured.",
                retrieval_date=datetime.now(timezone.utc).isoformat(),
            )
        return ProviderResponse(
            provider_name=self.name,
            status="not_implemented",
            candidates=[],
            message="Datasheet provider reserved; no invented datasheets.",
            retrieval_date=datetime.now(timezone.utc).isoformat(),
        )
