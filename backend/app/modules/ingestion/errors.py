"""Ingestion domain errors."""


class IngestionError(Exception):
    """Base ingestion error."""

    def __init__(self, message: str, *, code: str = "ingestion_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class ValidationError(IngestionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="validation_error")


class NotFoundError(IngestionError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="not_found")
