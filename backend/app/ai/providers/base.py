"""LLMProvider abstract interface. Spec Section 34.2. ONLY way to call any LLM."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass


@dataclass
class LLMMessage:
    role: str
    content: str  # "system"|"user"|"assistant"


@dataclass
class LLMResponse:
    content: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    finish_reason: str


class LLMProvider(ABC):
    @abstractmethod
    async def complete(
        self,
        messages: list[LLMMessage],
        temperature: float = 0.3,
        max_tokens: int = 1024,
        response_format: str | None = None,
    ) -> LLMResponse: ...
    @abstractmethod
    async def stream(
        self, messages: list[LLMMessage], temperature: float = 0.3, max_tokens: int = 1024
    ) -> AsyncIterator[str]: ...
    @abstractmethod
    async def embed(self, text: str) -> list[float]: ...
    @property
    @abstractmethod
    def model_name(self) -> str: ...
    @property
    @abstractmethod
    def provider_name(self) -> str: ...
