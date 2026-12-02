"""Chat clients for the two LLM providers (chosen by LLM_PROVIDER), with optional tool calling.

Both providers are hidden behind the same two methods:
    complete(system, user)             -> answer text
    chat(system, messages, tools)      -> one assistant turn: text and/or tool calls

Messages use a small provider-neutral format that each client converts:
    {"role": "user", "content": str}
    {"role": "assistant", "content": str, "tool_calls": [ToolCall, ...], "raw": provider data}
    {"role": "tool", "tool_call_id": str, "name": str, "content": str}
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

import anthropic
import httpx

from app.config import Settings

Message = dict[str, Any]


class LLMError(RuntimeError):
    """Raised when the language model cannot produce an answer."""


@dataclass(frozen=True)
class ToolSpec:
    """A tool the model may call. `parameters` is a JSON Schema object."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    """The model asking us to run a tool."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class AssistantTurn:
    """One reply from the model: text, tool calls, or both."""

    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw: Any = None  # provider-specific content we must send back unchanged (Anthropic)


class ChatClient(Protocol):
    """What the rest of the app needs from a language model."""

    def complete(self, system: str, user: str) -> str: ...

    def chat(
        self, system: str, messages: list[Message], tools: list[ToolSpec] | None = None
    ) -> AssistantTurn: ...


class OllamaChat:
    """Local model served by Ollama."""

    def __init__(
        self, base_url: str, model: str, client: httpx.Client | None = None, timeout: float = 300
    ) -> None:
        self._base_url = base_url
        self._model = model
        self._client = client
        self._timeout = timeout

    @staticmethod
    def _convert(system: str, messages: list[Message]) -> list[Message]:
        out: list[Message] = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "assistant" and m.get("tool_calls"):
                out.append(
                    {
                        "role": "assistant",
                        "content": m.get("content", ""),
                        "tool_calls": [
                            {"function": {"name": c.name, "arguments": c.arguments}}
                            for c in m["tool_calls"]
                        ],
                    }
                )
            elif m["role"] == "tool":
                out.append({"role": "tool", "tool_name": m["name"], "content": m["content"]})
            else:
                out.append({"role": m["role"], "content": m["content"]})
        return out

    def chat(
        self, system: str, messages: list[Message], tools: list[ToolSpec] | None = None
    ) -> AssistantTurn:
        payload: dict[str, Any] = {
            "model": self._model,
            "stream": False,
            # temperature 0 = least random, so the same question gives the same answer.
            "options": {"temperature": 0},
            "messages": self._convert(system, messages),
        }
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters,
                    },
                }
                for t in tools
            ]
        client = self._client or httpx.Client(timeout=self._timeout)
        try:
            response = client.post(f"{self._base_url}/api/chat", json=payload)
            response.raise_for_status()
            message = response.json()["message"]
            text = (message.get("content") or "").strip()
            calls = []
            for index, raw_call in enumerate(message.get("tool_calls") or []):
                function = raw_call["function"]
                arguments = function.get("arguments") or {}
                if isinstance(arguments, str):  # some models return the arguments as JSON text
                    arguments = json.loads(arguments)
                calls.append(ToolCall(f"call_{index}", function["name"], arguments))
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
            raise LLMError(f"Ollama chat call failed: {exc}") from exc
        finally:
            if self._client is None:
                client.close()
        if not text and not calls:
            raise LLMError("Ollama returned an empty answer")
        return AssistantTurn(text, calls)

    def complete(self, system: str, user: str) -> str:
        return self.chat(system, [{"role": "user", "content": user}]).text


class AnthropicChat:
    """Claude via the Anthropic API."""

    def __init__(self, api_key: str, model: str, client: Any | None = None) -> None:
        if client is None:
            if not api_key:
                raise LLMError("ANTHROPIC_API_KEY is not set (put it in .env)")
            client = anthropic.Anthropic(api_key=api_key)
        self._client = client
        self._model = model

    @staticmethod
    def _convert(messages: list[Message]) -> list[Message]:
        out: list[Message] = []
        for m in messages:
            if m["role"] == "tool":
                block = {
                    "type": "tool_result",
                    "tool_use_id": m["tool_call_id"],
                    "content": m["content"],
                }
                previous = out[-1] if out else None
                if (
                    previous
                    and previous["role"] == "user"
                    and isinstance(previous["content"], list)
                ):
                    previous["content"].append(block)  # all results for one turn go in ONE message
                else:
                    out.append({"role": "user", "content": [block]})
            elif m["role"] == "assistant":
                # Re-send the model's own content blocks unchanged (including any thinking blocks).
                out.append({"role": "assistant", "content": m.get("raw") or m["content"]})
            else:
                out.append({"role": "user", "content": m["content"]})
        return out

    def chat(
        self, system: str, messages: list[Message], tools: list[ToolSpec] | None = None
    ) -> AssistantTurn:
        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": 2000,
            "system": system,
            "messages": self._convert(messages),
            # No temperature: current Claude models reject non-default sampling settings.
            # effort "low": a grounded lookup does not need deep reasoning.
            "output_config": {"effort": "low"},
        }
        if tools:
            kwargs["tools"] = [
                {"name": t.name, "description": t.description, "input_schema": t.parameters}
                for t in tools
            ]
        try:
            response = self._client.messages.create(**kwargs)
        except anthropic.APIError as exc:
            raise LLMError(f"Anthropic API call failed: {exc}") from exc
        if response.stop_reason == "refusal":
            raise LLMError("The model declined to answer this request")
        text = "".join(b.text for b in response.content if b.type == "text").strip()
        calls = [
            ToolCall(b.id, b.name, dict(b.input)) for b in response.content if b.type == "tool_use"
        ]
        if not text and not calls:
            raise LLMError("The model returned no text")
        return AssistantTurn(text, calls, raw=response.content)

    def complete(self, system: str, user: str) -> str:
        return self.chat(system, [{"role": "user", "content": user}]).text


def get_chat_client(settings: Settings) -> ChatClient:
    """Build the chat client selected by LLM_PROVIDER."""
    if settings.llm_provider == "ollama":
        return OllamaChat(settings.ollama_base_url, settings.ollama_chat_model)
    if settings.llm_provider == "anthropic":
        return AnthropicChat(settings.anthropic_api_key, settings.anthropic_model)
    raise LLMError(f"Unknown LLM_PROVIDER: {settings.llm_provider!r}")
