"""Configurable manufacturer API provider (disabled unless credentials exist)."""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.config import Settings
from app.modules.identification.providers.base_provider import ProviderResponse


class ManufacturerProvider:
    name = "manufacturer_api"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.api_key = getattr(settings, "manufacturer_api_key", "") or ""
        self.base_url = getattr(settings, "manufacturer_api_base_url", "") or ""

    def search(
        self,
        *,
        manufacturer: str | None,
        part_number: str | None,
        markings: str | None,
        category: str | None,
    ) -> ProviderResponse:
        if not self.api_key or not self.base_url:
            return ProviderResponse(
                provider_name=self.name,
                status="disabled",
                candidates=[],
                message="Manufacturer API not configured (missing credentials).",
                retrieval_date=datetime.now(timezone.utc).isoformat(),
            )
        # Real HTTP calls would go here. Never invent successful responses.
        return ProviderResponse(
            provider_name=self.name,
            status="not_implemented",
            candidates=[],
            message="Manufacturer API configured but HTTP adapter not enabled in Phase 2.",
            retrieval_date=datetime.now(timezone.utc).isoformat(),
        )
