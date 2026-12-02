import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.db import RetrievedChunk
from app.embeddings import EmbeddingError
from app.llm import LLMError
from app.main import app, get_chat, get_retriever
from app.prompts import NOT_FOUND_ANSWER


class FakeChat:
    def __init__(self, error: Exception | None = None) -> None:
        self.calls = 0
        self.error = error

    def complete(self, system: str, user: str) -> str:
        self.calls += 1
        if self.error:
            raise self.error
        return "Check UDP 500/4500 [vpn-troubleshooting.md]"


@pytest.fixture
def chat() -> FakeChat:
    return FakeChat()


def make_client(chat: FakeChat, chunks=None, retriever_error: Exception | None = None):
    def retriever(question: str) -> list[RetrievedChunk]:
        if retriever_error:
            raise retriever_error
        return chunks or []

    app.dependency_overrides[get_retriever] = lambda: retriever
    app.dependency_overrides[get_chat] = lambda: chat
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, similarity_threshold=0.6
    )
    return TestClient(app)


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    app.dependency_overrides.clear()


VPN_CHUNK = RetrievedChunk("vpn-troubleshooting.md", "Error 809", "text", 0.87)


def test_covered_question_returns_answer_and_sources(chat: FakeChat) -> None:
    client = make_client(chat, [VPN_CHUNK])
    response = client.post("/ask", json={"question": "VPN error 809?"})
    assert response.status_code == 200
    body = response.json()
    assert body["answered_from_runbooks"] is True
    assert "vpn-troubleshooting.md" in body["answer"]
    assert body["sources"] == [
        {"source": "vpn-troubleshooting.md", "heading": "Error 809", "score": 0.87}
    ]
    assert chat.calls == 1


def test_uncovered_question_returns_not_found_without_model_call(chat: FakeChat) -> None:
    weak = RetrievedChunk("wifi-and-network.md", "Guest", "text", 0.45)
    client = make_client(chat, [weak])
    response = client.post("/ask", json={"question": "Hotel expense policy?"})
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == NOT_FOUND_ANSWER
    assert body["sources"] == []
    assert body["answered_from_runbooks"] is False
    assert chat.calls == 0


@pytest.mark.parametrize(
    "payload", [{}, {"question": ""}, {"question": "ab"}, {"question": "x" * 1001}]
)
def test_invalid_question_is_rejected(chat: FakeChat, payload: dict) -> None:
    client = make_client(chat, [VPN_CHUNK])
    assert client.post("/ask", json=payload).status_code == 422
    assert chat.calls == 0


def test_llm_failure_gives_503_without_leaking_details() -> None:
    client = make_client(FakeChat(LLMError("secret internal detail")), [VPN_CHUNK])
    response = client.post("/ask", json={"question": "VPN error 809?"})
    assert response.status_code == 503
    assert "secret" not in response.text


def test_embedding_failure_gives_503(chat: FakeChat) -> None:
    client = make_client(chat, retriever_error=EmbeddingError("ollama down"))
    assert client.post("/ask", json={"question": "VPN error 809?"}).status_code == 503


def test_health_reports_degraded_when_database_unreachable(chat: FakeChat) -> None:
    client = make_client(chat)
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, database_url="postgresql://x:y@127.0.0.1:1/none"
    )
    body = client.get("/health").json()
    assert body["status"] == "degraded"
    assert body["database"] is False
    assert body["llm_provider"] == "ollama"
