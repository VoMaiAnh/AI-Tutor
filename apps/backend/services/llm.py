"""LLM client helpers for Ollama chat generation."""

import json
import re
from collections.abc import AsyncGenerator
from typing import Any

import httpx
from loguru import logger

from ..core.config import settings

ChatMessages = list[dict[str, str]]


class LLMService:
    """Small Ollama client for the /api/chat endpoint."""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL
        self.timeout = settings.OLLAMA_TIMEOUT
        self.options = {
            "num_ctx": settings.OLLAMA_NUM_CTX,
            "num_predict": settings.OLLAMA_NUM_PREDICT,
            "num_thread": settings.OLLAMA_NUM_THREAD,
        }
        # Turned off for the rest of the process if the model rejects the option
        # (models created without thinking support answer 400 to "think").
        self._send_think = settings.OLLAMA_DISABLE_THINKING
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self.timeout, transport=self._transport)

    def _payload(self, messages: ChatMessages, stream: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": stream,
            "options": self.options,
        }
        if self._send_think:
            payload["think"] = False
        return payload

    def _should_retry_without_think(self, status_code: int, body: str) -> bool:
        if self._send_think and status_code == 400 and "think" in body.lower():
            logger.warning(f"Model {self.model} does not accept 'think'; retrying without it")
            self._send_think = False
            return True
        return False

    async def chat(self, messages: ChatMessages) -> str:
        """Generate a complete assistant reply."""
        async with self._client() as client:
            response = await client.post(
                f"{self.base_url}/api/chat", json=self._payload(messages, stream=False)
            )
            if self._should_retry_without_think(response.status_code, response.text):
                response = await client.post(
                    f"{self.base_url}/api/chat", json=self._payload(messages, stream=False)
                )
            response.raise_for_status()
            data = response.json()
            return clean_model_response(data.get("message", {}).get("content", ""))

    async def stream_chat(self, messages: ChatMessages) -> AsyncGenerator[str, None]:
        """Stream visible reply text, with any <think> blocks removed."""
        think_filter = ThinkTagFilter()
        async with self._client() as client:
            for attempt in range(2):
                async with client.stream(
                    "POST", f"{self.base_url}/api/chat", json=self._payload(messages, stream=True)
                ) as response:
                    if response.status_code >= 400:
                        body = (await response.aread()).decode(errors="replace")
                        if attempt == 0 and self._should_retry_without_think(
                            response.status_code, body
                        ):
                            continue
                        response.raise_for_status()

                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        data = json.loads(line)
                        if data.get("error"):
                            raise httpx.HTTPError(f"Ollama error: {data['error']}")
                        visible = think_filter.feed(data.get("message", {}).get("content", ""))
                        if visible:
                            yield visible
                        if data.get("done"):
                            break
                    tail = think_filter.flush()
                    if tail:
                        yield tail
                    return


llm_service = LLMService()


def clean_model_response(response: str) -> str:
    """Remove local model reasoning tags before returning text to users."""
    without_thinking = re.sub(r"<think>.*?(</think>|$)", "", response, flags=re.DOTALL)
    return without_thinking.strip()


class ThinkTagFilter:
    """Incrementally strip <think>...</think> blocks from streamed text.

    Tags may be split across chunks, so text that could be the start of a tag is
    held back until the next chunk arrives. Leading whitespace of the reply (models
    emit blank lines after </think>) is dropped.
    """

    OPEN = "<think>"
    CLOSE = "</think>"

    def __init__(self) -> None:
        self._buffer = ""
        self._inside = False
        self._started = False

    def feed(self, text: str) -> str:
        self._buffer += text
        output: list[str] = []
        while True:
            if self._inside:
                end = self._buffer.find(self.CLOSE)
                if end == -1:
                    self._buffer = self._buffer[-(len(self.CLOSE) - 1):]
                    break
                self._buffer = self._buffer[end + len(self.CLOSE):]
                self._inside = False
            else:
                start = self._buffer.find(self.OPEN)
                if start == -1:
                    keep = _partial_tag_suffix(self._buffer, self.OPEN)
                    output.append(self._buffer[: len(self._buffer) - keep])
                    self._buffer = self._buffer[len(self._buffer) - keep:]
                    break
                output.append(self._buffer[:start])
                self._buffer = self._buffer[start + len(self.OPEN):]
                self._inside = True
        return self._emit("".join(output))

    def flush(self) -> str:
        """Return held-back text at end of stream (nothing if a think block never closed)."""
        rest = "" if self._inside else self._buffer
        self._buffer = ""
        return self._emit(rest)

    def _emit(self, text: str) -> str:
        if not self._started:
            text = text.lstrip()
            self._started = bool(text)
        return text


def _partial_tag_suffix(text: str, tag: str) -> int:
    """Length of the longest suffix of text that is a proper prefix of tag."""
    for length in range(min(len(tag) - 1, len(text)), 0, -1):
        if text.endswith(tag[:length]):
            return length
    return 0
