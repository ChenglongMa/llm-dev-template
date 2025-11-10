"""OpenAI provider implementation."""

from __future__ import annotations

from typing import Any

from openai import OpenAI

from ..config.settings import Settings
from ..monitoring import record_openai_usage
from ..monitoring.token_usage import TokenUsage, UsageSink
from .base import LLMProvider, LLMResponse


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, settings: Settings, *, sink: UsageSink | None = None):
        self._settings = settings
        self._sink = sink
        self._client = OpenAI(
            api_key=settings.openai_api_key.get_secret_value() if settings.openai_api_key else None,
            base_url=settings.openai_api_base,
        )

    def generate(self, prompt: str, *, model: str | None = None, **kwargs: Any) -> LLMResponse:
        model_name = model or self._settings.openai_model
        response = self._client.responses.create(model=model_name, input=prompt, **kwargs)
        text_output = _first_text_chunk(response)
        if self._sink:
            record_openai_usage(response, sink=self._sink)
        usage = None
        if getattr(response, "usage", None):
            usage = TokenUsage(
                provider=self.name,
                prompt_tokens=getattr(response.usage, "prompt_tokens", 0),
                completion_tokens=getattr(response.usage, "completion_tokens", 0),
                total_tokens=getattr(response.usage, "total_tokens", 0),
                model=model_name,
            )
        return LLMResponse(message=text_output, raw=response, usage=usage)


def _first_text_chunk(response: Any) -> str:
    """Extract first text chunk from the responses API payload."""

    outputs = getattr(response, "output", None) or []
    for item in outputs:
        content = getattr(item, "content", [])
        for block in content:
            if block.type == "output_text":
                return block.text
            if block.type == "text":
                return getattr(block, "text", "")
    return ""
