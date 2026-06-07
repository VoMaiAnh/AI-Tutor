"""LLM client helpers for Ollama generation."""

import json
import re
from collections.abc import AsyncGenerator

import httpx

from ..core.config import settings


class LLMService:
    """Small Ollama client used before the full LangGraph layer is added."""

    def __init__(self) -> None:
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL
        self.timeout = settings.OLLAMA_TIMEOUT
        self.options = {
            "num_ctx": settings.OLLAMA_NUM_CTX,
            "num_predict": settings.OLLAMA_NUM_PREDICT,
            "num_thread": settings.OLLAMA_NUM_THREAD,
        }

    async def generate(self, prompt: str, system: str | None = None) -> str:
        """Generate a complete response from Ollama."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": self.options,
        }
        if system:
            payload["system"] = system

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(f"{self.base_url}/api/generate", json=payload)
            response.raise_for_status()
            data = response.json()
            return clean_model_response(data.get("response", ""))

    async def stream_generate(
        self,
        prompt: str,
        system: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream text chunks from Ollama."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": True,
            "options": self.options,
        }
        if system:
            payload["system"] = system

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream("POST", f"{self.base_url}/api/generate", json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    data = json.loads(line)
                    token = data.get("response")
                    if token:
                        yield token
                    if data.get("done"):
                        break


llm_service = LLMService()


def clean_model_response(response: str) -> str:
    """Remove local model reasoning tags before returning text to users."""
    without_thinking = re.sub(r"<think>.*?</think>", "", response, flags=re.DOTALL)
    return without_thinking.strip()
