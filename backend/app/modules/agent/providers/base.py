"""LLM provider abstraction — optional, never silently activated."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str | None
    available: bool
    error: str | None = None
    metadata: dict[str, Any] | None = None


class BaseLLMProvider(ABC):
    name: str = "base"

    @abstractmethod
    def available(self) -> bool:
        ...

    @abstractmethod
    def generate(self, *, system: str, user: str) -> LLMResult:
        ...

    def status(self) -> dict[str, Any]:
        return {"provider": self.name, "available": self.available()}
