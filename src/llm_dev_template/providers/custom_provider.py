"""Generic OpenAI-compatible provider via HTTPX."""

from __future__ import annotations

from typing import Any

import httpx

from ..config.settings import Settings
from ..monitoring import record_custom_usage
from ..monitoring.token_usage import TokenUsage, UsageSink
from .base import LLMProvider, LLMResponse


class CustomProvider(LLMProvider):
    name = "custom"

    def __init__(self, settings: Settings, *, sink: UsageSink | None = None):
        if not settings.custom_api_base:
            raise ValueError("CUSTOM_API_BASE must be set for custom providers")
        self._settings = settings
        self._sink = sink
        self._client = httpx.Client(base_url=settings.custom_api_base, timeout=30)

    def generate(self, prompt: str, *, model: str | None = None, **kwargs: Any) -> LLMResponse:
        payload = {"model": model or self._settings.custom_model, "messages": [{"role": "user", "content": prompt}], **kwargs}
        headers = {"Authorization": f"Bearer {self._settings.custom_api_key.get_secret_value()}"} if self._settings.custom_api_key else {}
        response = self._client.post("/v1/chat/completions", json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        message = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        usage_data = data.get("usage", {})
        usage = TokenUsage(
            provider=self.name,
            prompt_tokens=usage_data.get("prompt_tokens", 0),
            completion_tokens=usage_data.get("completion_tokens", 0),
            total_tokens=usage_data.get("total_tokens", 0),
            model=payload["model"],
        )
        if self._sink:
            record_custom_usage(
                provider=self.name,
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
                model=payload["model"],
                sink=self._sink,
                metadata={"base_url": self._settings.custom_api_base},
            )
        return LLMResponse(message=message, raw=data, usage=usage)
