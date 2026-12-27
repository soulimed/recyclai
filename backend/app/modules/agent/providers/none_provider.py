"""Default provider — deterministic path only; no network."""

from __future__ import annotations

from app.modules.agent.providers.base import BaseLLMProvider, LLMResult


class NoneLLMProvider(BaseLLMProvider):
    name = "none"

    def available(self) -> bool:
        return False

    def generate(self, *, system: str, user: str) -> LLMResult:
        return LLMResult(
            text="",
            provider=self.name,
            model=None,
            available=False,
            error="No LLM provider configured (llm_provider=none)",
        )
