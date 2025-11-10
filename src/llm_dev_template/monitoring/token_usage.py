"""Token usage monitoring utilities for different LLM stacks."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Protocol

from prometheus_client import Counter


@dataclass(slots=True)
class TokenUsage:
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    model: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class UsageSink(Protocol):
    """A minimal protocol for sending token usage metrics to sinks."""

    def emit(self, usage: TokenUsage) -> None:  # pragma: no cover - interface
        ...


class ConsoleSink:
    """Default sink that logs token usage to stdout."""

    def emit(self, usage: TokenUsage) -> None:
        print(
            (
                f"[token-monitor] provider={usage.provider} model={usage.model} "
                f"prompt={usage.prompt_tokens} completion={usage.completion_tokens} "
                f"total={usage.total_tokens} metadata={usage.metadata}"
            )
        )


_PROM_COUNTERS: Dict[str, Counter] = {}


class PrometheusSink:
    """Sink that exposes counters via the Prometheus Python client."""

    def __init__(self, *, namespace: str = "llm_template") -> None:
        self._prompt = _prom_counter(
            name="prompt_tokens_total",
            documentation="Prompt tokens consumed per provider/model.",
            namespace=namespace,
        )
        self._completion = _prom_counter(
            name="completion_tokens_total",
            documentation="Completion tokens consumed per provider/model.",
            namespace=namespace,
        )
        self._total = _prom_counter(
            name="llm_tokens_total",
            documentation="Total tokens consumed per provider/model.",
            namespace=namespace,
        )

    def emit(self, usage: TokenUsage) -> None:
        labels = (usage.provider, usage.model or "unknown")
        self._prompt.labels(*labels).inc(usage.prompt_tokens)
        self._completion.labels(*labels).inc(usage.completion_tokens)
        self._total.labels(*labels).inc(usage.total_tokens)


def record_openai_usage(response: Any, *, sink: UsageSink | None = None) -> None:
    """Capture usage information from the OpenAI Python SDK response."""

    sink = sink or ConsoleSink()
    usage = getattr(response, "usage", None)
    if not usage:
        return
    payload = TokenUsage(
        provider="openai",
        prompt_tokens=getattr(usage, "prompt_tokens", 0),
        completion_tokens=getattr(usage, "completion_tokens", 0),
        total_tokens=getattr(usage, "total_tokens", 0),
        model=getattr(response, "model", None),
    )
    sink.emit(payload)


def record_custom_usage(*, provider: str, prompt_tokens: int, completion_tokens: int, model: str | None = None,
                        sink: UsageSink | None = None, metadata: dict[str, Any] | None = None) -> None:
    """Helper for community / custom providers."""

    sink = sink or ConsoleSink()
    sink.emit(
        TokenUsage(
            provider=provider,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            model=model,
            metadata=metadata or {},
        )
    )


def _prom_counter(*, name: str, documentation: str, namespace: str) -> Counter:
    key = f"{namespace}:{name}"
    if key in _PROM_COUNTERS:
        return _PROM_COUNTERS[key]
    counter = Counter(
        name,
        documentation,
        labelnames=("provider", "model"),
        namespace=namespace,
    )
    _PROM_COUNTERS[key] = counter
    return counter
