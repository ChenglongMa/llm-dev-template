"""Grok (xAI) provider implementation."""

from __future__ import annotations

from typing import Any

import httpx

from ..config.settings import Settings
from ..monitoring import record_custom_usage
from ..monitoring.token_usage import TokenUsage, UsageSink
from .base import LLMProvider, LLMResponse

_API_URL = "https://api.x.ai/v1/chat/completions"


class GrokProvider(LLMProvider):
    name = "grok"

    def __init__(self, settings: Settings, *, sink: UsageSink | None = None):
        if not settings.grok_api_key:
            raise ValueError("GROK_API_KEY must be provided")
        self._settings = settings
        self._sink = sink
        self._client = httpx.Client(timeout=httpx.Timeout(30.0))

    def generate(self, prompt: str, *, model: str | None = None, **kwargs: Any) -> LLMResponse:
        model_name = model or self._settings.grok_model
        payload = {
            "model": model_name,
            "messages": [{"role": "user", "content": prompt}],
            **kwargs,
        }
        headers = {"Authorization": f"Bearer {self._settings.grok_api_key.get_secret_value()}"}
        response = self._client.post(_API_URL, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        message = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        usage_data = data.get("usage", {})
        usage = TokenUsage(
            provider=self.name,
            prompt_tokens=usage_data.get("prompt_tokens", 0),
            completion_tokens=usage_data.get("completion_tokens", 0),
            total_tokens=usage_data.get("total_tokens", 0),
            model=model_name,
        )
        if self._sink:
            record_custom_usage(
                provider=self.name,
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
                model=model_name,
                sink=self._sink,
                metadata={"endpoint": _API_URL},
            )
        return LLMResponse(message=message, raw=data, usage=usage)
