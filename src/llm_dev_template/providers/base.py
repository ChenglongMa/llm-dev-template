"""Base protocol for LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Mapping

from ..monitoring.token_usage import TokenUsage


@dataclass(slots=True)
class LLMResponse:
    message: str
    raw: Any
    usage: TokenUsage | None = None


class LLMProvider(ABC):
    name: str

    @abstractmethod
    def generate(self, prompt: str, **kwargs: Any) -> LLMResponse:  # pragma: no cover - interface
        ...

    def supports_streaming(self) -> bool:
        return False

    def metadata(self) -> Mapping[str, Any]:
        return {}
