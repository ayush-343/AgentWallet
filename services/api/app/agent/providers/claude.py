"""
Claude, through the Anthropic API. Optional: it needs an API key and costs money to call.
"""

from __future__ import annotations

from typing import Any

import anthropic

from app.agent.providers.base import (
    ChatModel,
    Conversation,
    ModelError,
    Reply,
    ToolCall,
    ToolResults,
)

MAX_TOKENS = 8000
# If a safety check declines a request, the API tries it again on another Claude model.
FALLBACK: dict[str, Any] = {
    "betas": ["server-side-fallback-2026-07-01"],
    "fallbacks": "default",
}


class ClaudeModel(ChatModel):
    provider = "claude"

    def __init__(self, model: str, client: anthropic.AsyncAnthropic) -> None:
        self.model = model
        self.client = client

    async def problem(self) -> str | None:
        client = self.client
        if client.api_key or client.auth_token or client.credentials:
            return None
        return "Claude is not set up. Run: ant auth login, or add ANTHROPIC_API_KEY to .env."

    async def extract(self, system: str, text: str, schema: dict[str, Any]) -> Reply:
        response = await self.send(
            system,
            [{"role": "user", "content": text}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        )
        return _to_reply(response)

    def start(
        self, system: str, text: str, tools: list[dict[str, Any]], done: ToolResults
    ) -> Conversation:
        return _ClaudeConversation(self, system, text, tools, done)

    async def send(self, system: str, messages: list[Any], **options: Any) -> Any:
        if problem := await self.problem():
            raise ModelError(problem)
        try:
            response = await self.client.beta.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=messages,
                **options,
                **FALLBACK,
            )
        except anthropic.AuthenticationError as err:
            raise ModelError("Claude did not accept the API key.") from err
        except anthropic.NotFoundError as err:
            raise ModelError(f"Claude has no model called {self.model}.") from err
        except anthropic.RateLimitError as err:
            raise ModelError("Claude is busy: the rate limit was reached.") from err
        except anthropic.APIStatusError as err:
            raise ModelError(f"Claude answered with an error ({err.status_code}).") from err
        except anthropic.APIConnectionError as err:
            raise ModelError("Claude could not be reached.") from err
        except anthropic.AnthropicError as err:
            raise ModelError("Claude sent an answer that could not be read.") from err
        # A reply that stopped for any other reason can hold half a tool call.
        if response.stop_reason not in ("end_turn", "tool_use"):
            raise ModelError(f"Claude stopped early ({response.stop_reason}).")
        return response


class _ClaudeConversation(Conversation):
    def __init__(
        self,
        model: ClaudeModel,
        system: str,
        text: str,
        tools: list[dict[str, Any]],
        done: ToolResults,
    ) -> None:
        self.model = model
        self.system = system
        self.tools = [
            {
                "name": tool["name"],
                "description": tool["description"],
                "input_schema": tool["parameters"],
                "strict": True,
            }
            for tool in tools
        ]
        self.messages: list[Any] = [{"role": "user", "content": text}]
        if done:
            calls = [
                {"type": "tool_use", "id": call.id, "name": call.name, "input": call.arguments}
                for call, _ in done
            ]
            self.messages.append({"role": "assistant", "content": calls})
            self.answer(done)

    async def ask(self) -> Reply:
        response = await self.model.send(
            self.system, self.messages, tools=self.tools, output_config={"effort": "low"}
        )
        # Kept exactly as it came: thinking blocks are only valid unchanged.
        self.messages.append({"role": "assistant", "content": response.content})
        return _to_reply(response)

    def answer(self, results: ToolResults) -> None:
        self.messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "tool_use_id": call.id, "content": text}
                    for call, text in results
                ],
            }
        )


def _to_reply(response: Any) -> Reply:
    texts = [block.text for block in response.content if block.type == "text"]
    return Reply(
        text=texts[-1].strip() if texts else "",
        calls=[
            ToolCall(block.id, block.name, dict(block.input))
            for block in response.content
            if block.type == "tool_use"
        ],
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )
