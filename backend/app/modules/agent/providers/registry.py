"""Provider registry — explicit configuration only."""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.modules.agent.providers.base import BaseLLMProvider
from app.modules.agent.providers.none_provider import NoneLLMProvider
from app.modules.agent.providers.openai_compatible import OpenAICompatibleProvider


def get_provider(settings: Settings | None = None) -> BaseLLMProvider:
    cfg = settings or get_settings()
    name = (cfg.llm_provider or "none").strip().lower()
    if name in {"openai", "openai_compatible"}:
        provider = OpenAICompatibleProvider(cfg)
        if provider.available():
            return provider
        # Configured but missing key → still return instance that reports error
        return provider
    return NoneLLMProvider()


def provider_status(settings: Settings | None = None) -> dict:
    cfg = settings or get_settings()
    provider = get_provider(cfg)
    return {
        "configured_provider": (cfg.llm_provider or "none"),
        "model": cfg.llm_model,
        "base_url_set": bool(cfg.llm_base_url),
        "api_key_set": bool(cfg.openai_api_key),
        "polish_enabled": bool(cfg.assistant_enable_llm_polish),
        "available": provider.available(),
        "active_provider": provider.name,
        "deterministic_mode": not provider.available() or not cfg.assistant_enable_llm_polish,
        "note": "Retrieval and grounded answers work without an LLM",
    }
