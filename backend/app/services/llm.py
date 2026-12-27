from abc import ABC, abstractmethod

import httpx

from ..core.config import get_settings


class LLMProvider(ABC):
    @abstractmethod
    async def respond(self, system: str, message: str) -> str:
        raise NotImplementedError


class MockLLMProvider(LLMProvider):
    async def respond(self, system: str, message: str) -> str:
        return ""


class GroqProvider(LLMProvider):
    async def respond(self, system: str, message: str) -> str:
        settings = get_settings()
        if not settings.groq_api_key:
            raise RuntimeError("Groq API key is not configured")
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                json={
                    "model": settings.llm_model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": message},
                    ],
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]


class OpenRouterProvider(LLMProvider):
    async def respond(self, system: str, message: str) -> str:
        settings = get_settings()
        if not settings.openrouter_api_key:
            raise RuntimeError("OpenRouter API key is not configured")
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
                json={
                    "model": settings.openrouter_model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": message},
                    ],
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    if settings.llm_provider.lower() == "groq":
        return GroqProvider()
    if settings.llm_provider.lower() == "openrouter":
        return OpenRouterProvider()
    return MockLLMProvider()
