"""Optional OpenAI-compatible chat provider (explicit config only)."""

from __future__ import annotations

import json
from urllib import error, request

from app.core.config import Settings
from app.modules.agent.providers.base import BaseLLMProvider, LLMResult


class OpenAICompatibleProvider(BaseLLMProvider):
    name = "openai_compatible"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.api_key = (settings.openai_api_key or "").strip()
        self.model = settings.llm_model or "gpt-4o-mini"
        self.base_url = (settings.llm_base_url or "https://api.openai.com/v1").rstrip("/")
        self.timeout = float(settings.llm_timeout_seconds or 30)

    def available(self) -> bool:
        return bool(self.api_key)

    def generate(self, *, system: str, user: str) -> LLMResult:
        if not self.available():
            return LLMResult(
                text="",
                provider=self.name,
                model=self.model,
                available=False,
                error="OPENAI_API_KEY not configured",
            )
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.1,
        }
        req = request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310 — explicit opt-in URL
                body = json.loads(resp.read().decode("utf-8"))
            text = body["choices"][0]["message"]["content"]
            return LLMResult(
                text=text,
                provider=self.name,
                model=self.model,
                available=True,
                metadata={"usage": body.get("usage")},
            )
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            return LLMResult(
                text="",
                provider=self.name,
                model=self.model,
                available=True,
                error=f"HTTP {exc.code}: {detail}",
            )
        except Exception as exc:  # noqa: BLE001
            return LLMResult(
                text="",
                provider=self.name,
                model=self.model,
                available=True,
                error=str(exc),
            )
