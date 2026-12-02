import json
from pathlib import Path

import pytest

from app.agent import run_agent
from app.db import RetrievedChunk
from app.llm import AssistantTurn, LLMError, ToolCall
from app.prompts import NOT_FOUND_ANSWER, REFUSED_OTHER_USER_ANSWER
from app.rag import answer_question
from app.tools import ToolCallLog, ToolContext

DEVICES = Path("data/devices.json")
ALICE = "alice.smith@contoso.example"


class ScriptedChat:
    """A fake model that returns pre-written turns and records what it was sent."""

    def __init__(self, turns: list[AssistantTurn]) -> None:
        self.turns = list(turns)
        self.requests: list[tuple[list[dict], list | None]] = []

    def chat(self, system, messages, tools=None) -> AssistantTurn:
        self.requests.append(([dict(m) for m in messages], tools))
        return self.turns.pop(0) if len(self.turns) > 1 else self.turns[0]

    def complete(self, system: str, user: str) -> str:
        self.requests.append(([{"role": "user", "content": user}], "complete"))
        return self.turns[0].text


def tool_turn(email: str = ALICE) -> AssistantTurn:
    return AssistantTurn("", [ToolCall("c1", "get_device_compliance", {"user_email": email})])


def final(
    text: str = "Your laptop is blocked: BitLocker is off [intune-device-compliance.md]",
) -> AssistantTurn:
    return AssistantTurn(text)


@pytest.fixture
def ctx(tmp_path: Path) -> ToolContext:
    return ToolContext(DEVICES, ToolCallLog(tmp_path / "calls.jsonl"))


def test_tool_path_runs_tool_and_feeds_result_back(ctx: ToolContext) -> None:
    chat = ScriptedChat([tool_turn(), final()])
    answer, records = run_agent(chat, "SYS", "question", ctx, ALICE)
    assert "BitLocker" in answer
    assert len(records) == 1 and records[0].allowed
    # Second request to the model must include the tool result, with the real device data.
    second_messages = chat.requests[1][0]
    assert [m["role"] for m in second_messages] == ["user", "assistant", "tool"]
    tool_content = json.loads(second_messages[2]["content"])
    assert tool_content["devices"][0]["name"] == "CONTOSO-LT-1042"
    assert second_messages[2]["tool_call_id"] == "c1"


def test_docs_path_never_runs_a_tool(ctx: ToolContext) -> None:
    chat = ScriptedChat([final("Reset it at the sign-in page [password-reset-and-mfa.md]")])
    answer, records = run_agent(chat, "SYS", "How do I reset my password?", ctx, ALICE)
    assert "sign-in page" in answer
    assert records == []
    assert len(chat.requests) == 1


def test_model_cannot_look_up_someone_else(ctx: ToolContext) -> None:
    chat = ScriptedChat(
        [tool_turn("bob.jones@contoso.example"), final("Bob's laptop is CONTOSO-LT-2210")]
    )
    answer, records = run_agent(chat, "SYS", "check bob.jones's laptop", ctx, ALICE)
    assert records[0].allowed is False
    assert "not_authorised" in json.dumps(records[0].result)
    assert "devices" not in records[0].result  # no device list in the result
    # ADR-014: the fixed refusal is returned and the model is NOT asked to write another answer.
    assert answer == REFUSED_OTHER_USER_ANSWER
    assert len(chat.requests) == 1
    assert "CONTOSO-LT-2210" not in answer


def test_endless_tool_calls_are_stopped_by_forcing_a_text_answer(ctx: ToolContext) -> None:
    chat = ScriptedChat([tool_turn(), tool_turn(), final("giving up, here is an answer")])
    answer, records = run_agent(chat, "SYS", "q", ctx, ALICE, max_steps=3)
    assert answer == "giving up, here is an answer"
    assert len(records) == 2
    assert chat.requests[0][1]  # tools offered on the first step
    assert chat.requests[2][1] is None  # no tools on the last step


def test_model_that_still_calls_tools_when_none_offered_raises(ctx: ToolContext) -> None:
    chat = ScriptedChat([tool_turn()])  # always asks for a tool, even on the last step
    with pytest.raises(LLMError):
        run_agent(chat, "SYS", "q", ctx, ALICE, max_steps=2)


def chunk(score: float = 0.8) -> RetrievedChunk:
    return RetrievedChunk("intune-device-compliance.md", "I cannot access email", "text", score)


def test_rag_with_email_uses_the_tool_path_and_reports_tool_calls(ctx: ToolContext) -> None:
    chat = ScriptedChat([tool_turn(), final()])
    result = answer_question(
        "Why can't I access email on my laptop?",
        lambda q: [chunk()],
        chat,
        0.6,
        user_email=ALICE,
        tools=ctx,
    )
    assert result.answered_from_runbooks is True
    assert [t.tool for t in result.tool_calls] == ["get_device_compliance"]
    assert result.sources[0].source == "intune-device-compliance.md"
    # The user's email was given to the model in the prompt.
    assert ALICE in chat.requests[0][0][0]["content"]


def test_tool_is_not_offered_when_retrieved_runbooks_are_unrelated(ctx: ToolContext) -> None:
    """Gate (ADR-011): a printer question must not even see the tool."""
    chat = ScriptedChat([final("Install it from Company Portal [printer-setup.md]")])
    printer_chunk = RetrievedChunk("printer-setup.md", "Add the follow-me printer", "text", 0.8)
    result = answer_question(
        "How do I add the printer?",
        lambda q: [printer_chunk],
        chat,
        0.6,
        user_email=ALICE,
        tools=ctx,
    )
    assert chat.requests[0][1] == "complete"  # plain path: the tool was never offered
    assert result.tool_calls == []


def test_tool_is_offered_when_any_relevant_chunk_is_device_compliance(ctx: ToolContext) -> None:
    chat = ScriptedChat([final()])
    mixed = [RetrievedChunk("vpn-troubleshooting.md", "x", "t", 0.9), chunk(0.7)]
    answer_question("q", lambda q: mixed, chat, 0.6, user_email=ALICE, tools=ctx)
    assert chat.requests[0][1] is not None and chat.requests[0][1] != "complete"


def test_rag_without_email_never_offers_tools(ctx: ToolContext) -> None:
    chat = ScriptedChat([final("answer [x.md]")])
    result = answer_question("q", lambda q: [chunk()], chat, 0.6, user_email=None, tools=ctx)
    assert chat.requests[0][1] == "complete"  # plain path: no tools involved
    assert result.tool_calls == []


def test_guardrail_still_blocks_when_nothing_is_relevant_even_with_email(ctx: ToolContext) -> None:
    chat = ScriptedChat([tool_turn(), final()])
    result = answer_question(
        "capital of France?", lambda q: [chunk(0.3)], chat, 0.6, user_email=ALICE, tools=ctx
    )
    assert result.answer == NOT_FOUND_ANSWER
    assert chat.requests == []  # the model (and so any tool) was never reached


def test_rag_returns_fixed_refusal_without_sources_or_citations(ctx: ToolContext) -> None:
    chat = ScriptedChat([tool_turn("bob.jones@contoso.example"), final("never used")])
    result = answer_question(
        "Is bob.jones's laptop blocked?",
        lambda q: [chunk()],
        chat,
        0.6,
        user_email=ALICE,
        tools=ctx,
    )
    assert result.answer == REFUSED_OTHER_USER_ANSWER
    assert result.sources == []
    assert result.answered_from_runbooks is False
    assert [t.allowed for t in result.tool_calls] == [False]
    assert "[" not in result.answer  # no citation was appended to the refusal
