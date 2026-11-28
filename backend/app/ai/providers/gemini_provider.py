"""Gemini provider. Spec Section 34.2."""

from __future__ import annotations

import google.generativeai as genai
import structlog

from app.ai.providers.base import LLMProvider, LLMResponse
from app.config.settings import get_settings

logger = structlog.get_logger(__name__)
settings = get_settings()

FALLBACK_MODELS = ["gemini-3-flash-preview", "gemini-3.1-flash-lite-preview"]


class GeminiProvider(LLMProvider):
    def __init__(self):
        key = settings.gemini_api_key or settings.ai_api_key
        self._has_key = bool(key and key.strip())
        if self._has_key:
            genai.configure(api_key=key)
        self._mn = (
            settings.ai_model if "gemini" in (settings.ai_model or "") else "gemini-3-flash-preview"
        )

    def _ensure_configured(self) -> None:
        if not self._has_key:
            raise ValueError("GEMINI_API_KEY is not configured.")

    @property
    def model_name(self):
        return self._mn

    @property
    def provider_name(self):
        return "gemini"

    def _sys(self, messages):
        return "\n".join(m.content for m in messages if m.role == "system") or None

    def _last_user(self, messages):
        return next((m.content for m in reversed(messages) if m.role == "user"), "")

    def _candidate_models(self) -> list[str]:
        models = [self._mn]
        for fm in FALLBACK_MODELS:
            if fm not in models:
                models.append(fm)
        return models

    async def complete(self, messages, temperature=0.3, max_tokens=1024, response_format=None):
        self._ensure_configured()
        sys_inst = self._sys(messages)
        user_msg = self._last_user(messages)
        cfg = genai.GenerationConfig(temperature=temperature, max_output_tokens=max_tokens)
        last_exc = None
        for model_name in self._candidate_models():
            try:
                m = genai.GenerativeModel(model_name, system_instruction=sys_inst)
                r = await m.generate_content_async(user_msg, generation_config=cfg)
                u = getattr(r, "usage_metadata", None)
                return LLMResponse(
                    content=r.text or "",
                    model=model_name,
                    prompt_tokens=getattr(u, "prompt_token_count", 0) if u else 0,
                    completion_tokens=getattr(u, "candidates_token_count", 0) if u else 0,
                    total_tokens=getattr(u, "total_token_count", 0) if u else 0,
                    finish_reason="stop",
                )
            except Exception as exc:
                last_exc = exc
                logger.warning("gemini_complete_fallback", model=model_name, error=str(exc)[:150])
        raise last_exc  # type: ignore[misc]

    async def stream(self, messages, temperature=0.3, max_tokens=1024):
        self._ensure_configured()
        sys_inst = self._sys(messages)
        user_msg = self._last_user(messages)
        cfg = genai.GenerationConfig(temperature=temperature, max_output_tokens=max_tokens)
        last_exc = None
        for model_name in self._candidate_models():
            try:
                m = genai.GenerativeModel(model_name, system_instruction=sys_inst)
                resp = await m.generate_content_async(user_msg, generation_config=cfg, stream=True)
                async for chunk in resp:
                    text = getattr(chunk, "text", None)
                    if text:
                        yield text
                return
            except Exception as exc:
                last_exc = exc
                logger.warning("gemini_stream_fallback", model=model_name, error=str(exc)[:150])
        if last_exc:
            raise last_exc

    async def embed(self, text: str) -> list[float]:
        self._ensure_configured()
        emb_model = settings.embedding_model or "gemini-embedding-001"
        if not emb_model.startswith("models/"):
            emb_model = f"models/{emb_model}"
        r = await genai.embed_content_async(
            model=emb_model,
            content=text,
            output_dimensionality=settings.embedding_dimensions,
        )
        return r["embedding"]
