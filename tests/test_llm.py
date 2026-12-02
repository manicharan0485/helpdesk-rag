import json
from types import SimpleNamespace

import httpx
import pytest

from app.config import Settings
from app.llm import AnthropicChat, LLMError, OllamaChat, get_chat_client


def _ollama(handler) -> OllamaChat:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OllamaChat("http://x", "llama3.2", client=client)


def test_ollama_sends_system_and_user_and_returns_text() -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"content": "  the answer \n"}})

    assert _ollama(handler).complete("SYS", "USER") == "the answer"
    body = seen["body"]
    assert body["model"] == "llama3.2"
    assert body["stream"] is False
    assert body["options"]["temperature"] == 0
    assert body["messages"] == [
        {"role": "system", "content": "SYS"},
        {"role": "user", "content": "USER"},
    ]


def test_ollama_http_error_becomes_llm_error() -> None:
    with pytest.raises(LLMError):
        _ollama(lambda r: httpx.Response(500, text="boom")).complete("s", "u")


def test_ollama_empty_answer_is_an_error() -> None:
    with pytest.raises(LLMError):
        _ollama(lambda r: httpx.Response(200, json={"message": {"content": " "}})).complete(
            "s", "u"
        )


class FakeAnthropic:
    """Stands in for anthropic.Anthropic; records the request."""

    def __init__(self, content, stop_reason: str = "end_turn") -> None:
        self.kwargs: dict = {}
        self._response = SimpleNamespace(content=content, stop_reason=stop_reason)
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.kwargs = kwargs
        return self._response


def _text(value: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=value)


def test_anthropic_request_shape_and_text_extraction() -> None:
    fake = FakeAnthropic(
        [SimpleNamespace(type="thinking", text="x"), _text("Hello "), _text("world")]
    )
    chat = AnthropicChat("", "claude-sonnet-5-5", client=fake)
    assert chat.complete("SYS", "USER") == "Hello world"
    assert fake.kwargs["model"] == "claude-sonnet-5-5"
    assert fake.kwargs["system"] == "SYS"
    assert fake.kwargs["messages"] == [{"role": "user", "content": "USER"}]
    assert "temperature" not in fake.kwargs  # rejected by current models


def test_anthropic_refusal_is_an_error() -> None:
    chat = AnthropicChat("", "m", client=FakeAnthropic([_text("no")], stop_reason="refusal"))
    with pytest.raises(LLMError):
        chat.complete("s", "u")


def test_anthropic_no_text_is_an_error() -> None:
    chat = AnthropicChat("", "m", client=FakeAnthropic([]))
    with pytest.raises(LLMError):
        chat.complete("s", "u")


def test_anthropic_without_key_fails_clearly() -> None:
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):
        AnthropicChat("", "m")


def test_provider_switch() -> None:
    base = {"_env_file": None}
    assert isinstance(get_chat_client(Settings(llm_provider="ollama", **base)), OllamaChat)
    assert isinstance(
        get_chat_client(Settings(llm_provider="anthropic", anthropic_api_key="k", **base)),
        AnthropicChat,
    )
    with pytest.raises(LLMError):
        get_chat_client(Settings(llm_provider="bogus", **base))
