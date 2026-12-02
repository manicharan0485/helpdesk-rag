"""Chat clients for the two LLM providers, chosen by LLM_PROVIDER."""

from typing import Any, Protocol

import anthropic
import httpx

from app.config import Settings


class LLMError(RuntimeError):
    """Raised when the language model cannot produce an answer."""


class ChatClient(Protocol):
    """Anything that can turn a system prompt and a user message into answer text."""

    def complete(self, system: str, user: str) -> str: ...


class OllamaChat:
    """Local model served by Ollama."""

    def __init__(
        self, base_url: str, model: str, client: httpx.Client | None = None, timeout: float = 300
    ) -> None:
        self._base_url = base_url
        self._model = model
        self._client = client
        self._timeout = timeout

    def complete(self, system: str, user: str) -> str:
        payload = {
            "model": self._model,
            "stream": False,
            # temperature 0 = least random, so the same question gives the same answer.
            "options": {"temperature": 0},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        client = self._client or httpx.Client(timeout=self._timeout)
        try:
            response = client.post(f"{self._base_url}/api/chat", json=payload)
            response.raise_for_status()
            text = response.json()["message"]["content"]
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise LLMError(f"Ollama chat call failed: {exc}") from exc
        finally:
            if self._client is None:
                client.close()
        if not text.strip():
            raise LLMError("Ollama returned an empty answer")
        return text.strip()


class AnthropicChat:
    """Claude via the Anthropic API."""

    def __init__(self, api_key: str, model: str, client: Any | None = None) -> None:
        if client is None:
            if not api_key:
                raise LLMError("ANTHROPIC_API_KEY is not set (put it in .env)")
            client = anthropic.Anthropic(api_key=api_key)
        self._client = client
        self._model = model

    def complete(self, system: str, user: str) -> str:
        try:
            # No temperature: current Claude models reject non-default sampling settings.
            # effort "low": a grounded lookup does not need deep reasoning.
            response = self._client.messages.create(
                model=self._model,
                max_tokens=2000,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"effort": "low"},
            )
        except anthropic.APIError as exc:
            raise LLMError(f"Anthropic API call failed: {exc}") from exc
        if response.stop_reason == "refusal":
            raise LLMError("The model declined to answer this request")
        text = "".join(b.text for b in response.content if b.type == "text").strip()
        if not text:
            raise LLMError("The model returned no text")
        return text


def get_chat_client(settings: Settings) -> ChatClient:
    """Build the chat client selected by LLM_PROVIDER."""
    if settings.llm_provider == "ollama":
        return OllamaChat(settings.ollama_base_url, settings.ollama_chat_model)
    if settings.llm_provider == "anthropic":
        return AnthropicChat(settings.anthropic_api_key, settings.anthropic_model)
    raise LLMError(f"Unknown LLM_PROVIDER: {settings.llm_provider!r}")
