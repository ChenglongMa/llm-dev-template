"""Google Gemini provider implementation."""

from __future__ import annotations

from typing import Any

from ..config.settings import Settings
from ..monitoring import record_custom_usage
from ..monitoring.token_usage import TokenUsage, UsageSink
from .base import LLMProvider, LLMResponse


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, settings: Settings, *, sink: UsageSink | None = None):
        try:
            import google.generativeai as genai  # type: ignore
        except ImportError as exc:  # pragma: no cover - optional dependency guard
            raise ImportError(
                "Google Gemini SDK is missing. Install it via `uv add google-generativeai`."
            ) from exc

        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY must be provided")
        self._settings = settings
        self._sink = sink
        genai.configure(api_key=settings.gemini_api_key.get_secret_value())
        self._client = genai.GenerativeModel(settings.gemini_model)

    def generate(self, prompt: str, *, model: str | None = None, **kwargs: Any) -> LLMResponse:
        response = self._client.generate_content(prompt, **kwargs)
        message_parts: list[str] = []
        for candidate in getattr(response, "candidates", []) or []:
            content = getattr(candidate, "content", None)
            parts = getattr(content, "parts", []) if content else []
            for part in parts:
                if hasattr(part, "text") and part.text:
                    message_parts.append(part.text)
        text = "\n".join(message_parts).strip()
        usage_meta = getattr(response, "usage_metadata", None)
        usage = TokenUsage(
            provider=self.name,
            prompt_tokens=getattr(usage_meta, "prompt_token_count", 0),
            completion_tokens=getattr(usage_meta, "candidates_token_count", 0),
            total_tokens=getattr(usage_meta, "total_token_count", 0),
            model=model or self._settings.gemini_model,
        )
        if self._sink and usage.total_tokens:
            safety = []
            first_candidate = (getattr(response, "candidates", []) or [None])[0]
            if first_candidate and getattr(first_candidate, "safety_ratings", None):
                safety = [rating.category for rating in first_candidate.safety_ratings if hasattr(rating, "category")]
            record_custom_usage(
                provider=self.name,
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
                sink=self._sink,
                model=usage.model,
                metadata={"safety_ratings": safety},
            )
        return LLMResponse(message=text, raw=response, usage=usage)
