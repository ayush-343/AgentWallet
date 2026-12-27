"""
The list of models that the dashboard offers has to say truthfully which ones work.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
from httpx import AsyncClient

from app.config import get_settings
from tests.helpers import K8S_KEY, agent

pytestmark = pytest.mark.usefixtures("seeded")


@pytest.fixture
def ollama_has(monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    def use(*names: str, running: bool = True) -> None:
        def handler(_: httpx.Request) -> httpx.Response:
            if not running:
                raise httpx.ConnectError("refused")
            return httpx.Response(200, json={"models": [{"name": name} for name in names]})

        monkeypatch.setattr("app.agent.providers.TRANSPORT", httpx.MockTransport(handler))

    return use


@pytest.fixture(autouse=True)
def _no_claude_sign_in(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", "/nonexistent")


async def options(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/v1/agent/models")
    assert response.status_code == 200
    return {option["provider"]: option for option in response.json()}


async def test_an_installed_model_is_ready(client: AsyncClient, ollama_has: Any) -> None:
    ollama_has("other:1b", "qwen3.5:4b")
    found = await options(client)
    assert (found["ollama"]["ready"], found["ollama"]["note"]) == (True, None)
    assert found["ollama"]["model"] == "qwen3.5:4b"
    assert found["deterministic"]["ready"] is True
    assert [p for p, option in found.items() if option["is_default"]] == ["deterministic"]


async def test_a_missing_model_says_how_to_get_it(client: AsyncClient, ollama_has: Any) -> None:
    ollama_has("other:1b")
    found = await options(client)
    assert found["ollama"]["ready"] is False
    assert "ollama pull qwen3.5:4b" in found["ollama"]["note"]


async def test_ollama_that_is_off_says_how_to_start_it(
    client: AsyncClient, ollama_has: Any
) -> None:
    ollama_has(running=False)
    found = await options(client)
    assert (found["ollama"]["ready"], "ollama serve" in found["ollama"]["note"]) == (False, True)


async def test_claude_is_ready_once_it_has_a_key(
    client: AsyncClient, ollama_has: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    ollama_has()
    without = (await options(client))["claude"]
    assert (without["ready"], "ANTHROPIC_API_KEY" in without["note"]) == (False, True)
    monkeypatch.setattr(get_settings(), "ANTHROPIC_API_KEY", "test")
    assert (await options(client))["claude"]["ready"] is True


async def test_only_the_owner_sees_the_models(client: AsyncClient) -> None:
    response = await client.get("/api/v1/agent/models", headers=agent(K8S_KEY))
    assert response.status_code == 403
