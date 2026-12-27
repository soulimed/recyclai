"""Provider adapters for component identification."""

from app.core.config import Settings
from app.modules.identification.providers.component_database_provider import ComponentDatabaseProvider
from app.modules.identification.providers.datasheet_provider import DatasheetProvider
from app.modules.identification.providers.local_catalog_provider import LocalCatalogProvider
from app.modules.identification.providers.manufacturer_provider import ManufacturerProvider


def build_providers(settings: Settings) -> list:
    return [
        LocalCatalogProvider(),
        ManufacturerProvider(settings),
        ComponentDatabaseProvider(settings),
        DatasheetProvider(settings),
    ]
