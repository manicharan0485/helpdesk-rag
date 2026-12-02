"""Tool-calling behaviour of the two chat clients (no network: fakes only)."""

import json
from types import SimpleNamespace

import httpx
import pytest

from app.llm import AnthropicChat, LLMError, OllamaChat, ToolCall
from app.tools import GET_DEVICE_COMPLIANCE

TOOL_MESSAGES = [
    {"role": "user", "content": "Why is my laptop blocked?"},
    {
        "role": "assistant",
        "content": "",
        "tool_calls": [ToolCall("c1", "get_device_compliance", {"user_email": "a@b.example"})],
        "raw": None,
    },
    {
        "role": "tool",
        "tool_call_id": "c1",
        "name": "get_device_compliance",
        "content": '{"found": true}',
    },
]


def _ollama(handler) -> OllamaChat:
    return OllamaChat(
        "http://x", "llama3.2", client=httpx.Client(transport=httpx.MockTransport(handler))
    )


def test_ollama_sends_tool_definitions_and_parses_tool_calls() -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        message = {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "function": {
                        "name": "get_device_compliance",
                        "arguments": {"user_email": "a@b.example"},
                    }
                }
            ],
        }
        return httpx.Response(200, json={"message": message})

    turn = _ollama(handler).chat("SYS", [{"role": "user", "content": "q"}], [GET_DEVICE_COMPLIANCE])
    tool = seen["body"]["tools"][0]
    assert tool["type"] == "function"
    assert tool["function"]["name"] == "get_device_compliance"
    assert tool["function"]["parameters"]["required"] == ["user_email"]
    assert turn.text == ""
    assert turn.tool_calls == [
        ToolCall("call_0", "get_device_compliance", {"user_email": "a@b.example"})
    ]


def test_ollama_accepts_arguments_given_as_json_text() -> None:
    message = {"content": "", "tool_calls": [{"function": {"name": "t", "arguments": '{"x": 1}'}}]}
    turn = _ollama(lambda r: httpx.Response(200, json={"message": message})).chat("s", [], None)
    assert turn.tool_calls[0].arguments == {"x": 1}


def test_ollama_converts_tool_round_trip_messages() -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"content": "done"}})

    assert _ollama(handler).chat("SYS", TOOL_MESSAGES, None).text == "done"
    sent = seen["body"]["messages"]
    assert [m["role"] for m in sent] == ["system", "user", "assistant", "tool"]
    assert sent[2]["tool_calls"][0]["function"]["arguments"] == {"user_email": "a@b.example"}
    assert sent[3]["tool_name"] == "get_device_compliance"
    assert "tools" not in seen["body"]  # none offered, none sent


def test_ollama_bad_tool_arguments_become_llm_error() -> None:
    message = {"content": "", "tool_calls": [{"function": {"name": "t", "arguments": "{not json"}}]}
    with pytest.raises(LLMError):
        _ollama(lambda r: httpx.Response(200, json={"message": message})).chat("s", [], None)


class FakeAnthropic:
    def __init__(self, content, stop_reason: str = "tool_use") -> None:
        self.kwargs: dict = {}
        self._response = SimpleNamespace(content=content, stop_reason=stop_reason)
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.kwargs = kwargs
        return self._response


def test_anthropic_sends_tools_and_parses_tool_use_blocks() -> None:
    blocks = [
        SimpleNamespace(type="thinking", thinking=""),
        SimpleNamespace(
            type="tool_use",
            id="toolu_1",
            name="get_device_compliance",
            input={"user_email": "a@b.example"},
        ),
    ]
    fake = FakeAnthropic(blocks)
    turn = AnthropicChat("", "claude-sonnet-5-5", client=fake).chat(
        "SYS", [{"role": "user", "content": "q"}], [GET_DEVICE_COMPLIANCE]
    )
    tool = fake.kwargs["tools"][0]
    assert tool["name"] == "get_device_compliance"
    assert tool["input_schema"]["type"] == "object"
    assert "tool_choice" not in fake.kwargs  # forced tool use is rejected by current models
    assert turn.tool_calls == [
        ToolCall("toolu_1", "get_device_compliance", {"user_email": "a@b.example"})
    ]
    assert turn.raw is blocks  # kept so it can be sent back unchanged


def test_anthropic_round_trip_resends_raw_blocks_and_groups_tool_results() -> None:
    raw = [SimpleNamespace(type="thinking", thinking="..."), SimpleNamespace(type="tool_use")]
    messages = [
        TOOL_MESSAGES[0],
        {**TOOL_MESSAGES[1], "raw": raw},
        TOOL_MESSAGES[2],
        {"role": "tool", "tool_call_id": "c2", "name": "t", "content": "{}"},
    ]
    fake = FakeAnthropic([SimpleNamespace(type="text", text="done")], stop_reason="end_turn")
    AnthropicChat("", "m", client=fake).chat("SYS", messages, None)
    sent = fake.kwargs["messages"]
    assert [m["role"] for m in sent] == ["user", "assistant", "user"]
    assert sent[1]["content"] is raw  # thinking blocks preserved exactly
    results = sent[2]["content"]
    assert [r["tool_use_id"] for r in results] == ["c1", "c2"]  # both results in ONE message
    assert all(r["type"] == "tool_result" for r in results)
    assert "tools" not in fake.kwargs
