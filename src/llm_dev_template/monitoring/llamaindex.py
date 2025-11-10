"""LlamaIndex callback helper for token accounting."""

from __future__ import annotations

from typing import Any

from .token_usage import ConsoleSink, TokenUsage, UsageSink


def build_llamaindex_token_handler(*, sink: UsageSink | None = None):
    """Return a TokenCountingHandler that emits usage metrics to the sink."""

    try:
        from llama_index.core.callbacks import CBEventType, TokenCountingHandler
    except ImportError as exc:  # pragma: no cover - optional dependency guard
        raise ImportError(
            "LlamaIndex is not installed. Install the `llamaindex` extra: `uv add .[llamaindex]`"
        ) from exc

    sink = sink or ConsoleSink()

    class _LlamaIndexTokenReporter(TokenCountingHandler):
        def on_event_end(self, event_type: CBEventType, payload: dict[str, Any] | None, event_id: str,
                         parent_id: str | None, **kwargs: Any) -> None:  # type: ignore[override]
            super().on_event_end(event_type, payload, event_id, parent_id, **kwargs)
            if event_type.value.lower() != "llm":
                return
            sink.emit(
                TokenUsage(
                    provider="llamaindex",
                    prompt_tokens=getattr(self, "prompt_llm_token_count", 0),
                    completion_tokens=getattr(self, "completion_llm_token_count", 0),
                    total_tokens=getattr(self, "total_llm_token_count", 0),
                    model=(payload or {}).get("model_name"),
                    metadata={"event_id": event_id, "parent_id": parent_id},
                )
            )

    return _LlamaIndexTokenReporter()
