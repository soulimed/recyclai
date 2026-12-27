"""External provider interfaces for component intelligence."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ProviderCandidate:
    manufacturer: str | None
    part_number: str
    component_name: str | None = None
    component_category: str | None = None
    package_type: str | None = None
    datasheet_url: str | None = None
    technical_specifications: dict[str, Any] = field(default_factory=dict)
    provider_name: str = "unknown"
    source_url: str | None = None
    notes: str | None = None


@dataclass
class ProviderResponse:
    provider_name: str
    status: str
    candidates: list[ProviderCandidate] = field(default_factory=list)
    message: str | None = None
    retrieval_date: str | None = None


class ComponentProvider(Protocol):
    name: str

    def search(
        self,
        *,
        manufacturer: str | None,
        part_number: str | None,
        markings: str | None,
        category: str | None,
    ) -> ProviderResponse: ...
