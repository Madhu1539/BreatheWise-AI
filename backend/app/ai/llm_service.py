"""LLM service facade. Spec Section 34.2.

The ONLY way any service may call an LLM is through this module.
Direct SDK calls (openai.*, google.generativeai.*) are PROHIBITED outside providers/.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from functools import lru_cache

from app.ai.providers.base import LLMMessage, LLMProvider, LLMResponse
from app.config.settings import get_settings


@lru_cache(maxsize=1)
def _get_provider() -> LLMProvider:
    p = get_settings().ai_provider
    if p == "openai":
        from app.ai.providers.openai_provider import OpenAIProvider

        return OpenAIProvider()
    elif p == "gemini":
        from app.ai.providers.gemini_provider import GeminiProvider

        return GeminiProvider()
    raise ValueError(f"Unsupported AI provider: {p!r}")


def get_llm_provider() -> LLMProvider:
    return _get_provider()


class LLMService:
    """
    Thin facade over LLMProvider.
    Accepts both OpenAI-style message dicts and plain strings.
    """

    def __init__(self, provider: LLMProvider):
        self._provider = provider

    def _to_messages(self, prompt) -> list[LLMMessage]:
        if isinstance(prompt, str):
            return [LLMMessage(role="user", content=prompt)]
        return [LLMMessage(role=m["role"], content=m["content"]) for m in prompt]

    async def complete(
        self,
        prompt,
        temperature: float = 0.3,
        max_tokens: int = 1024,
        response_format: str | None = None,
    ) -> LLMResponse:
        messages = self._to_messages(prompt)
        return await self._provider.complete(messages, temperature, max_tokens, response_format)

    async def stream(
        self,
        prompt,
        temperature: float = 0.3,
        max_tokens: int = 1024,
    ) -> AsyncIterator[str]:
        messages = self._to_messages(prompt)
        async for token in self._provider.stream(messages, temperature, max_tokens):
            yield token

    async def embed(self, text: str) -> list[float]:
        return await self._provider.embed(text)

    @property
    def model_name(self) -> str:
        return self._provider.model_name

    @property
    def provider_name(self) -> str:
        return self._provider.provider_name


@lru_cache(maxsize=1)
def get_llm_service() -> LLMService:
    return LLMService(_get_provider())
