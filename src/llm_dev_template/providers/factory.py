"""Provider factory and registry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict

from ..config.settings import ProviderLiteral, Settings
from ..monitoring.token_usage import UsageSink
from .azure_openai_provider import AzureOpenAIProvider
from .base import LLMProvider
from .custom_provider import CustomProvider
from .gemini_provider import GeminiProvider
from .grok_provider import GrokProvider
from .openai_provider import OpenAIProvider

ProviderBuilder = Callable[[Settings, UsageSink | None], LLMProvider]


@dataclass
class ProviderRegistry:
    builders: Dict[str, ProviderBuilder]

    def register(self, name: str, builder: ProviderBuilder) -> None:
        self.builders[name] = builder

    def build(self, name: ProviderLiteral, settings: Settings, *, sink: UsageSink | None = None) -> LLMProvider:
        if name not in self.builders:
            raise KeyError(f"Unknown provider '{name}'")
        return self.builders[name](settings, sink)


_default_registry = ProviderRegistry(builders={})
_default_registry.register("openai", lambda settings, sink=None: OpenAIProvider(settings, sink=sink))
_default_registry.register("azure-openai", lambda settings, sink=None: AzureOpenAIProvider(settings, sink=sink))
_default_registry.register("grok", lambda settings, sink=None: GrokProvider(settings, sink=sink))
_default_registry.register("gemini", lambda settings, sink=None: GeminiProvider(settings, sink=sink))
_default_registry.register("custom", lambda settings, sink=None: CustomProvider(settings, sink=sink))


def build_provider(settings: Settings, *, provider_name: ProviderLiteral | None = None,
                   sink: UsageSink | None = None) -> LLMProvider:
    name = provider_name or settings.default_provider
    return _default_registry.build(name, settings, sink=sink)


__all__ = ["ProviderRegistry", "build_provider"]
