"""
What is sent to each model provider, and what is made of its answers. No network is used.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import anthropic
import httpx
import httpx2
import pytest

from app.agent.providers import get_model
from app.agent.providers.base import ChatModel, ModelError, ToolCall
from app.agent.providers.claude import ClaudeModel
from app.agent.providers.ollama import OllamaModel
from app.agent.tools import TOOLS

SCHEMA: dict[str, Any] = {"type": "object", "properties": {}}


def ollama(handler: Callable[[httpx.Request], httpx.Response]) -> OllamaModel:
    return OllamaModel("http://localhost:11434/", "small:1b", httpx.MockTransport(handler))


def ollama_answers(*messages: dict[str, Any]) -> tuple[OllamaModel, list[dict[str, Any]]]:
    sent: list[dict[str, Any]] = []
    waiting = list(messages)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "http://localhost:11434/api/chat"
        sent.append(json.loads(request.content))
        message = {"role": "assistant", "content": "", **waiting.pop(0)}
        body = {"message": message, "prompt_eval_count": 11, "eval_count": 7}
        return httpx.Response(200, json=body)

    return ollama(handler), sent


def claude_answers(*responses: dict[str, Any]) -> tuple[ClaudeModel, list[dict[str, Any]]]:
    sent: list[dict[str, Any]] = []
    waiting = list(responses)

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        body = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-test",
            "stop_sequence": None,
            "usage": {"input_tokens": 12, "output_tokens": 8},
            **waiting.pop(0),
        }
        return httpx2.Response(200, json=body)

    return claude(handler), sent


def claude(handler: Callable[[httpx2.Request], httpx2.Response]) -> ClaudeModel:
    http = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    client = anthropic.AsyncAnthropic(api_key="test", max_retries=0, http_client=http)
    return ClaudeModel("claude-test", client)


async def test_ollama_reads_an_order_with_a_schema() -> None:
    model, sent = ollama_answers({"content": ' {"what": "pens"} '})
    reply = await model.extract("Read it.", "Buy pens", SCHEMA)
    assert (reply.text, reply.input_tokens, reply.output_tokens) == ('{"what": "pens"}', 11, 7)
    assert sent[0]["format"] == SCHEMA
    assert (sent[0]["model"], sent[0]["stream"], sent[0]["think"]) == ("small:1b", False, False)
    assert sent[0]["options"]["temperature"] == 0


async def test_ollama_gets_its_own_calls_and_their_results_back() -> None:
    call = {"function": {"name": "search_catalog", "arguments": {"query": "pens"}}}
    model, sent = ollama_answers({"tool_calls": [call]}, {"content": "Done."})
    conversation = model.start("Be an agent.", "Buy pens", TOOLS, [])
    first = await conversation.ask()
    assert [(c.name, c.arguments) for c in first.calls] == [("search_catalog", {"query": "pens"})]
    conversation.answer([(first.calls[0], '{"items": []}')])
    assert (await conversation.ask()).text == "Done."

    assert [tool["function"]["name"] for tool in sent[0]["tools"]] == [t["name"] for t in TOOLS]
    assert [message["role"] for message in sent[1]["messages"]] == [
        "system",
        "user",
        "assistant",
        "tool",
    ]
    assert sent[1]["messages"][2]["tool_calls"] == [call]
    assert sent[1]["messages"][3]["content"] == '{"items": []}'


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (httpx.ConnectError("refused"), "ollama serve"),
        (httpx.ReadTimeout("slow"), "did not answer"),
        (httpx.Response(404, json={"error": "no model"}), "ollama pull small:1b"),
        (httpx.Response(500, text="broken"), "500"),
        (httpx.Response(200, text="not json"), "could not be read"),
        (httpx.Response(200, json=[]), "could not be read"),
    ],
)
async def test_ollama_problems_say_what_to_do(
    response: httpx.Response | Exception, message: str
) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        if isinstance(response, Exception):
            raise response
        return response

    with pytest.raises(ModelError, match=message):
        await ollama(handler).extract("Read it.", "Buy pens", SCHEMA)


async def test_claude_reads_an_order_with_a_schema() -> None:
    model, sent = claude_answers(
        {"stop_reason": "end_turn", "content": [{"type": "text", "text": '{"what": "pens"}'}]}
    )
    reply = await model.extract("Read it.", "Buy pens", SCHEMA)
    assert (reply.text, reply.input_tokens, reply.output_tokens) == ('{"what": "pens"}', 12, 8)
    assert sent[0]["output_config"]["format"] == {"type": "json_schema", "schema": SCHEMA}
    assert sent[0]["system"] == "Read it."


async def test_claude_gets_its_whole_answer_back_unchanged() -> None:
    content = [
        {"type": "thinking", "thinking": "", "signature": "abc"},
        {"type": "tool_use", "id": "toolu_1", "name": "check_budget", "input": {}},
        {"type": "tool_use", "id": "toolu_2", "name": "search_catalog", "input": {"query": "x"}},
    ]
    model, sent = claude_answers(
        {"stop_reason": "tool_use", "content": content},
        {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Done."}]},
    )
    conversation = model.start("Be an agent.", "Buy pens", TOOLS, [])
    first = await conversation.ask()
    conversation.answer([(call, f"result {n}") for n, call in enumerate(first.calls)])
    assert (await conversation.ask()).text == "Done."

    assert all(tool["strict"] for tool in sent[0]["tools"])
    assert sent[1]["messages"][1] == {"role": "assistant", "content": content}
    assert sent[1]["messages"][2]["content"] == [
        {"type": "tool_result", "tool_use_id": "toolu_1", "content": "result 0"},
        {"type": "tool_result", "tool_use_id": "toolu_2", "content": "result 1"},
    ]


async def test_a_search_made_for_the_model_looks_like_its_own() -> None:
    """Seller text must arrive as a tool result, never inside the user's own message."""
    done = [(ToolCall("call_0", "search_catalog", {"query": "pens"}), "seller text")]
    local, sent = ollama_answers({"content": "Done."})
    await local.start("Be an agent.", "Buy pens", TOOLS, done).ask()
    asked, call, result = sent[0]["messages"][1:]
    assert asked == {"role": "user", "content": "Buy pens"}
    assert call["tool_calls"][0]["function"]["name"] == "search_catalog"
    assert (result["role"], result["content"]) == ("tool", "seller text")

    hosted, sent = claude_answers({"stop_reason": "end_turn", "content": []})
    await hosted.start("Be an agent.", "Buy pens", TOOLS, done).ask()
    asked, call, result = sent[0]["messages"]
    assert asked == {"role": "user", "content": "Buy pens"}
    assert call["content"] == [
        {"type": "tool_use", "id": "call_0", "name": "search_catalog", "input": {"query": "pens"}}
    ]
    assert result["content"][0]["tool_use_id"] == "call_0"


@pytest.mark.parametrize("reason", ["refusal", "max_tokens", "schema_enforcement_failed"])
async def test_a_claude_answer_that_was_cut_short_is_never_used(reason: str) -> None:
    call = {"type": "tool_use", "id": "toolu_1", "name": "propose_purchase", "input": {}}
    model, _ = claude_answers({"stop_reason": reason, "content": [call]})
    with pytest.raises(ModelError, match=reason):
        await model.start("Be an agent.", "Buy pens", TOOLS, []).ask()


@pytest.mark.parametrize(
    ("status", "message"), [(401, "API key"), (404, "claude-test"), (429, "rate"), (529, "529")]
)
async def test_claude_problems_say_what_happened(status: int, message: str) -> None:
    model = claude(lambda _: httpx2.Response(status, json={"error": {"message": "no"}}))
    with pytest.raises(ModelError, match=message):
        await model.extract("Read it.", "Buy pens", SCHEMA)


async def test_claude_without_a_key_is_a_model_error(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", "/nonexistent")

    def refuse(_: httpx2.Request) -> httpx2.Response:
        raise AssertionError("nothing may be sent without a key")

    http = httpx2.AsyncClient(transport=httpx2.MockTransport(refuse))
    model = ClaudeModel("claude-test", anthropic.AsyncAnthropic(api_key=None, http_client=http))
    with pytest.raises(ModelError, match="ANTHROPIC_API_KEY"):
        await model.extract("Read it.", "Buy pens", SCHEMA)


@pytest.mark.parametrize(
    ("provider", "expected"),
    [("ollama", ("ollama", "qwen3.5:4b")), ("claude", ("claude", "claude-opus-5-6"))],
)
def test_the_provider_decides_the_model(provider: str, expected: tuple[str, str]) -> None:
    model = get_model(provider)
    assert isinstance(model, ChatModel)
    assert (model.provider, model.model) == expected


def test_the_offline_matcher_is_not_a_model() -> None:
    assert get_model("deterministic") is None
    assert get_model() is None
