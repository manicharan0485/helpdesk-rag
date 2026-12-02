from app.db import RetrievedChunk
from app.prompts import NOT_FOUND_ANSWER, SYSTEM_PROMPT
from app.rag import answer_question


class FakeChat:
    """Records calls so tests can prove whether the model was used."""

    def __init__(self, reply: str = "Do X [vpn-troubleshooting.md]") -> None:
        self.reply = reply
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        return self.reply


def chunk(source: str, heading: str, score: float, text: str = "body") -> RetrievedChunk:
    return RetrievedChunk(source, heading, text, score)


def test_below_threshold_returns_not_found_and_never_calls_model() -> None:
    chat = FakeChat()
    result = answer_question("hotel expenses?", lambda q: [chunk("a.md", "H", 0.40)], chat, 0.6)
    assert result.answer == NOT_FOUND_ANSWER
    assert result.sources == []
    assert result.answered_from_runbooks is False
    assert chat.calls == []


def test_empty_retrieval_returns_not_found() -> None:
    chat = FakeChat()
    result = answer_question("anything", lambda q: [], chat, 0.5)
    assert result.answered_from_runbooks is False
    assert chat.calls == []


def test_score_equal_to_threshold_counts_as_relevant() -> None:
    chat = FakeChat()
    result = answer_question("q", lambda q: [chunk("a.md", "H", 0.6)], chat, 0.6)
    assert result.answered_from_runbooks is True
    assert len(chat.calls) == 1


def test_relevant_question_calls_model_once_with_context_and_returns_sources() -> None:
    chat = FakeChat()
    chunks = [
        chunk("vpn-troubleshooting.md", "Error 809", 0.87, "UDP 500 and 4500 are blocked"),
        chunk("vpn-troubleshooting.md", "Error 691", 0.73),
    ]
    result = answer_question("VPN error 809?", lambda q: chunks, chat, 0.6)
    assert result.answer == "Do X [vpn-troubleshooting.md]"
    assert result.answered_from_runbooks is True
    assert [(s.source, s.heading) for s in result.sources] == [
        ("vpn-troubleshooting.md", "Error 809"),
        ("vpn-troubleshooting.md", "Error 691"),
    ]
    assert len(chat.calls) == 1
    system, user = chat.calls[0]
    assert system == SYSTEM_PROMPT
    assert "UDP 500 and 4500 are blocked" in user
    assert "VPN error 809?" in user
    assert "Excerpt from vpn-troubleshooting.md (section: Error 809):" in user


def test_chunks_below_threshold_are_not_sent_to_model_or_cited() -> None:
    chat = FakeChat()
    chunks = [chunk("a.md", "Good", 0.8, "GOODTEXT"), chunk("b.md", "Weak", 0.3, "WEAKTEXT")]
    result = answer_question("q", lambda q: chunks, chat, 0.6)
    assert "GOODTEXT" in chat.calls[0][1]
    assert "WEAKTEXT" not in chat.calls[0][1]
    assert [s.source for s in result.sources] == ["a.md"]


def test_model_refusal_is_reported_as_not_found_with_no_sources() -> None:
    chat = FakeChat("I don't know. I couldn't find this in the IT runbooks.")
    result = answer_question("q", lambda q: [chunk("a.md", "H", 0.9)], chat, 0.5)
    assert len(chat.calls) == 1  # the model WAS called; it decided to refuse
    assert result.answer == NOT_FOUND_ANSWER
    assert result.sources == []
    assert result.answered_from_runbooks is False


def test_duplicate_sections_are_cited_once() -> None:
    chat = FakeChat()
    chunks = [chunk("a.md", "Same", 0.9), chunk("a.md", "Same", 0.8)]
    result = answer_question("q", lambda q: chunks, chat, 0.5)
    assert len(result.sources) == 1
