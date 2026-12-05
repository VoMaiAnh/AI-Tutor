"""Ollama client: thinking-tag filtering and the "think" option fallback."""

import json

import httpx
import pytest

from apps.backend.services.llm import LLMService, ThinkTagFilter, clean_model_response


def _feed_all(chunks: list[str]) -> str:
    think_filter = ThinkTagFilter()
    return "".join(think_filter.feed(chunk) for chunk in chunks) + think_filter.flush()


def test_think_filter_removes_block_split_across_chunks() -> None:
    chunks = ["<thi", "nk>The user wants", " a verb</th", "ink>\n\nHablo ", "español."]

    assert _feed_all(chunks) == "Hablo español."


def test_think_filter_passes_plain_text_and_lookalike_tags() -> None:
    assert _feed_all(["Use <b>", "tener</b> ", "here <", "3"]) == "Use <b>tener</b> here <3"


def test_think_filter_drops_unclosed_block() -> None:
    assert _feed_all(["<think>still reasoning when the token budget ran out"]) == ""


def test_clean_model_response_handles_unclosed_block() -> None:
    assert clean_model_response("<think>a</think>\nAnswer") == "Answer"
    assert clean_model_response("<think>never closed") == ""


def _chat_line(content: str, done: bool = False) -> str:
    return json.dumps({"message": {"role": "assistant", "content": content}, "done": done})


async def test_chat_retries_without_think_when_model_rejects_it() -> None:
    payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        payloads.append(payload)
        if "think" in payload:
            return httpx.Response(400, json={"error": "model does not support thinking"})
        return httpx.Response(200, json={"message": {"content": "<think>x</think>Hola"}})

    service = LLMService(transport=httpx.MockTransport(handler))
    service._send_think = True

    assert await service.chat([{"role": "user", "content": "hi"}]) == "Hola"
    assert [("think" in payload) for payload in payloads] == [True, False]
    # The fallback sticks: later requests no longer send the option.
    await service.chat([{"role": "user", "content": "again"}])
    assert "think" not in payloads[-1]


async def test_stream_chat_retries_and_filters_thinking() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "think" in json.loads(request.content):
            return httpx.Response(400, text='{"error":"think value not supported"}')
        body = "\n".join(
            [_chat_line("<think>plan</think>"), _chat_line("\n\nBuenos "), _chat_line("días", True)]
        )
        return httpx.Response(200, text=body)

    service = LLMService(transport=httpx.MockTransport(handler))
    service._send_think = True

    tokens = [token async for token in service.stream_chat([{"role": "user", "content": "hi"}])]

    assert "".join(tokens) == "Buenos días"


async def test_chat_raises_on_other_errors() -> None:
    service = LLMService(
        transport=httpx.MockTransport(lambda request: httpx.Response(500, text="boom"))
    )

    with pytest.raises(httpx.HTTPStatusError):
        await service.chat([{"role": "user", "content": "hi"}])
