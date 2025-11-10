"""Azure OpenAI provider implementation."""

from __future__ import annotations

from typing import Any

from openai import AzureOpenAI

from ..config.settings import Settings
from ..monitoring.token_usage import TokenUsage, UsageSink, record_openai_usage
from .base import LLMProvider, LLMResponse


class AzureOpenAIProvider(LLMProvider):
    name = "azure-openai"

    def __init__(self, settings: Settings, *, sink: UsageSink | None = None):
        if not settings.azure_openai_endpoint or not settings.azure_openai_api_key:
            raise ValueError("Azure OpenAI endpoint and API key must be configured")
        self._settings = settings
        self._sink = sink
        self._deployment = settings.azure_openai_deployment or settings.openai_model
        self._client = AzureOpenAI(
            api_key=settings.azure_openai_api_key.get_secret_value(),
            azure_endpoint=settings.azure_openai_endpoint,
            api_version=settings.azure_openai_api_version,
        )

    def generate(self, prompt: str, *, model: str | None = None, **kwargs: Any) -> LLMResponse:
        deployment = model or self._deployment
        response = self._client.responses.create(model=deployment, input=prompt, **kwargs)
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
                model=deployment,
            )
        return LLMResponse(message=text_output, raw=response, usage=usage)


def _first_text_chunk(response: Any) -> str:
    outputs = getattr(response, "output", None) or []
    for item in outputs:
        content = getattr(item, "content", [])
        for block in content:
            if block.type == "output_text":
                return block.text
            if block.type == "text":
                return getattr(block, "text", "")
    return ""
