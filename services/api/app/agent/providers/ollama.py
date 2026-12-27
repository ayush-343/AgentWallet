"""
A model on this machine, served by Ollama.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.agent.providers.base import (
    ChatModel,
    Conversation,
    ModelError,
    Reply,
    ToolCall,
    ToolResults,
)

# The first call after a pause also loads the model from disk.
TIMEOUT_SECONDS = 90.0
CONNECT_SECONDS = 3.0


class OllamaModel(ChatModel):
    provider = "ollama"

    def __init__(
        self, base_url: str, model: str, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.transport = transport

    async def problem(self) -> str | None:
        try:
            async with httpx.AsyncClient(timeout=1.5, transport=self.transport) as client:
                response = await client.get(f"{self.base_url}/api/tags")
            installed = {entry["name"] for entry in response.json()["models"]}
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return self._not_running
        if self.model in installed or f"{self.model}:latest" in installed:
            return None
        return self._not_installed

    @property
    def _not_running(self) -> str:
        return f"Ollama is not running at {self.base_url}. Start it with: ollama serve"

    @property
    def _not_installed(self) -> str:
        return f"{self.model} is not installed. Run: ollama pull {self.model}"

    async def extract(self, system: str, text: str, schema: dict[str, Any]) -> Reply:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": text}]
        return _to_reply(await self.chat(messages, format=schema))

    def start(
        self, system: str, text: str, tools: list[dict[str, Any]], done: ToolResults
    ) -> Conversation:
        return _OllamaConversation(self, system, text, tools, done)

    async def chat(self, messages: list[dict[str, Any]], **options: Any) -> dict[str, Any]:
        body = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            # Small models answer these short questions as well without it, and several times faster
            "think": False,
            "keep_alive": "15m",
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 512},
            **options,
        }
        try:
            timeout = httpx.Timeout(TIMEOUT_SECONDS, connect=CONNECT_SECONDS)
            async with httpx.AsyncClient(timeout=timeout, transport=self.transport) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=body)
        except httpx.ReadTimeout as err:
            raise ModelError(
                f"{self.model} did not answer within {TIMEOUT_SECONDS:.0f} seconds."
            ) from err
        except httpx.HTTPError as err:
            raise ModelError(self._not_running) from err
        if response.status_code == httpx.codes.NOT_FOUND:
            raise ModelError(self._not_installed)
        if response.is_error:
            raise ModelError(f"Ollama answered with an error ({response.status_code}).")
        try:
            data: dict[str, Any] = response.json()
            return {"message": data["message"], **data}
        except (ValueError, KeyError, TypeError) as err:
            raise ModelError("Ollama sent an answer that could not be read.") from err


class _OllamaConversation(Conversation):
    def __init__(
        self,
        model: OllamaModel,
        system: str,
        text: str,
        tools: list[dict[str, Any]],
        done: ToolResults,
    ) -> None:
        self.model = model
        self.tools = [{"type": "function", "function": tool} for tool in tools]
        self.messages: list[dict[str, Any]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": text},
        ]
        if done:
            calls = [{"function": {"name": c.name, "arguments": c.arguments}} for c, _ in done]
            self.messages.append({"role": "assistant", "content": "", "tool_calls": calls})
            self.answer(done)

    async def ask(self) -> Reply:
        data = await self.model.chat(self.messages, tools=self.tools)
        self.messages.append(data["message"])
        return _to_reply(data)

    def answer(self, results: ToolResults) -> None:
        self.messages += [
            {"role": "tool", "tool_name": call.name, "content": text} for call, text in results
        ]


def _to_reply(data: dict[str, Any]) -> Reply:
    message = data["message"]
    calls = []
    for position, call in enumerate(message.get("tool_calls") or []):
        function = call.get("function") or {}
        arguments = function.get("arguments")
        calls.append(
            ToolCall(
                id=call.get("id") or f"call_{position}",
                name=str(function.get("name")),
                arguments=arguments if isinstance(arguments, dict) else {},
            )
        )
    return Reply(
        text=(message.get("content") or "").strip(),
        calls=calls,
        input_tokens=data.get("prompt_eval_count") or 0,
        output_tokens=data.get("eval_count") or 0,
    )
