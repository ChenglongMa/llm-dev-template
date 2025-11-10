"""LangChain callback handler for token usage metrics."""

from __future__ import annotations

from typing import Any

from .token_usage import ConsoleSink, TokenUsage, UsageSink


def build_langchain_token_handler(*, sink: UsageSink | None = None):
    """Return a LangChain callback handler that emits token metrics."""

    try:
        from langchain_core.callbacks import BaseCallbackHandler
    except ImportError as exc:  # pragma: no cover - optional dependency guard
        raise ImportError(
            "LangChain is not installed. Install the `langchain` extra: `uv add .[langchain]`"
        ) from exc

    sink = sink or ConsoleSink()

    class _LangChainTokenHandler(BaseCallbackHandler):
        def on_llm_end(self, response, *, run_id, parent_run_id, **kwargs):  # type: ignore[override]
            usage = (response.llm_output or {}).get("token_usage") if response else None
            if not usage:
                return
            sink.emit(
                TokenUsage(
                    provider="langchain",
                    prompt_tokens=usage.get("prompt_tokens", 0),
                    completion_tokens=usage.get("completion_tokens", 0),
                    total_tokens=usage.get("total_tokens", 0),
                    model=(response.llm_output or {}).get("model_name"),
                    metadata={
                        "run_id": str(run_id),
                        "parent_run_id": str(parent_run_id) if parent_run_id else None,
                    },
                )
            )

    return _LangChainTokenHandler()
