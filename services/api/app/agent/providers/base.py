"""
What the agent loop needs from a language model. Each provider keeps its own message format inside.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


class ModelError(Exception):
    """The model could not answer. The message is shown to the user."""


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class Reply:
    text: str
    calls: list[ToolCall]
    input_tokens: int
    output_tokens: int


# Every tool call of one message, with its result
ToolResults = list[tuple[ToolCall, str]]


class Conversation(ABC):
    @abstractmethod
    async def ask(self) -> Reply:
        """The model's next message. Raises ModelError."""

    @abstractmethod
    def answer(self, results: ToolResults) -> None:
        """Give the model the results of every call in its last message."""


class ChatModel(ABC):
    provider: str
    model: str

    @abstractmethod
    async def problem(self) -> str | None:
        """Why this model cannot be used right now, or None if it can."""

    @abstractmethod
    async def extract(self, system: str, text: str, schema: dict[str, Any]) -> Reply:
        """One question with a JSON answer that follows the schema. Raises ModelError."""

    @abstractmethod
    def start(
        self, system: str, text: str, tools: list[dict[str, Any]], done: ToolResults
    ) -> Conversation:
        """
        Begin a conversation. Each tool has a name, a description and JSON schema parameters.
        `done` holds calls that were made on the model's behalf before its first turn.
        """
