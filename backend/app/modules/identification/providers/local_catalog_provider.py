"""Local synthetic catalog provider (explicitly labelled fixtures)."""

from __future__ import annotations

from datetime import datetime, timezone

from app.modules.identification.normalize import normalize_manufacturer, normalize_part_number
from app.modules.identification.providers.base_provider import ProviderCandidate, ProviderResponse

# SYNTHETIC FIXTURES — not real manufacturer API data
SYNTHETIC_CATALOG = [
    {
        "manufacturer": "Texas Instruments",
        "part_number": "LM7805CT",
        "component_name": "LM7805 5V Linear Regulator",
        "component_category": "regulator",
        "component_family": "linear_regulator",
        "package_type": "TO-220",
        "technical_specifications": {"vout": "5V", "type": "linear"},
        "datasheet_url": None,
        "materials": [
            {"name": "Copper", "mass_fraction": "0.35", "unit": "fraction"},
            {"name": "Silicon metal", "mass_fraction": "0.05", "unit": "fraction"},
            {"name": "Tin-unknown-alloy", "mass_fraction": "0.02", "unit": "fraction"},
        ],
    },
    {
        "manufacturer": "STMicroelectronics",
        "part_number": "STM32F103C8T6",
        "component_name": "STM32F103 Medium-density MCU",
        "component_category": "microcontroller",
        "component_family": "arm_cortex_m3",
        "package_type": "LQFP48",
        "technical_specifications": {"core": "Cortex-M3", "flash_kb": 64},
        "datasheet_url": None,
        "materials": [
            {"name": "Silicon metal", "mass_fraction": "0.08", "unit": "fraction"},
            {"name": "Gold", "mass_fraction": "0.0001", "unit": "fraction"},
            {"name": "Copper", "mass_fraction": "0.20", "unit": "fraction"},
        ],
    },
]


class LocalCatalogProvider:
    name = "local_synthetic_catalog"

    def search(
        self,
        *,
        manufacturer: str | None,
        part_number: str | None,
        markings: str | None,
        category: str | None,
    ) -> ProviderResponse:
        needle_pn = normalize_part_number(part_number or markings or "")
        needle_mfr = normalize_manufacturer(manufacturer) if manufacturer else None
        candidates: list[ProviderCandidate] = []
        for row in SYNTHETIC_CATALOG:
            pn = normalize_part_number(row["part_number"])
            mfr = normalize_manufacturer(row["manufacturer"])
            if needle_pn and needle_pn not in pn and pn not in needle_pn:
                continue
            if needle_mfr and needle_mfr not in mfr and mfr not in needle_mfr:
                continue
            if category and category.lower() not in (row.get("component_category") or "").lower():
                continue
            if not needle_pn and not needle_mfr and not markings:
                continue
            candidates.append(
                ProviderCandidate(
                    manufacturer=row["manufacturer"],
                    part_number=row["part_number"],
                    component_name=row["component_name"],
                    component_category=row["component_category"],
                    package_type=row["package_type"],
                    datasheet_url=row.get("datasheet_url"),
                    technical_specifications=row.get("technical_specifications") or {},
                    provider_name=self.name,
                    source_url="synthetic://local-catalog",
                    notes="SYNTHETIC fixture — not an official manufacturer response.",
                )
            )
        return ProviderResponse(
            provider_name=self.name,
            status="ok",
            candidates=candidates,
            message="Synthetic local catalog only",
            retrieval_date=datetime.now(timezone.utc).isoformat(),
        )


def get_synthetic_materials(part_number: str) -> list[dict]:
    needle = normalize_part_number(part_number)
    for row in SYNTHETIC_CATALOG:
        if normalize_part_number(row["part_number"]) == needle:
            return list(row.get("materials") or [])
    return []
