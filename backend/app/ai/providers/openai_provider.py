"""OpenAI provider. Spec Section 34.2."""

from __future__ import annotations

import structlog
from openai import AsyncOpenAI

from app.ai.providers.base import LLMProvider, LLMResponse
from app.config.settings import get_settings

logger = structlog.get_logger(__name__)
settings = get_settings()


class OpenAIProvider(LLMProvider):
    def __init__(self):
        self._c = AsyncOpenAI(api_key=settings.ai_api_key, timeout=60.0, max_retries=2)
        self._ec = AsyncOpenAI(api_key=settings.embedding_api_key or settings.ai_api_key)

    @property
    def model_name(self):
        return settings.ai_model

    @property
    def provider_name(self):
        return "openai"

    async def complete(self, messages, temperature=0.3, max_tokens=1024, response_format=None):
        msgs = [{"role": m.role, "content": m.content} for m in messages]
        kw = {
            "model": self.model_name,
            "messages": msgs,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format == "json_object":
            kw["response_format"] = {"type": "json_object"}
        r = await self._c.chat.completions.create(**kw)
        ch = r.choices[0]
        return LLMResponse(
            content=ch.message.content or "",
            model=r.model,
            prompt_tokens=r.usage.prompt_tokens,
            completion_tokens=r.usage.completion_tokens,
            total_tokens=r.usage.total_tokens,
            finish_reason=ch.finish_reason or "stop",
        )

    async def stream(self, messages, temperature=0.3, max_tokens=1024):
        msgs = [{"role": m.role, "content": m.content} for m in messages]
        async with await self._c.chat.completions.create(
            model=self.model_name,
            messages=msgs,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        ) as s:
            async for chunk in s:
                d = chunk.choices[0].delta.content if chunk.choices else None
                if d:
                    yield d

    async def embed(self, text: str) -> list[float]:
        r = await self._ec.embeddings.create(
            model=settings.embedding_model, input=text, dimensions=settings.embedding_dimensions
        )
        return r.data[0].embedding
