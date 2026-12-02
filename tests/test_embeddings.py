import json

import httpx
import pytest

from app.embeddings import EmbeddingError, embed_documents, embed_query


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_embed_documents_sends_prefix_and_returns_vectors() -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2], [0.3, 0.4]]})

    result = embed_documents(["a", "b"], "http://x", "m", client=_client(handler))
    assert result == [[0.1, 0.2], [0.3, 0.4]]
    assert seen["body"]["model"] == "m"
    assert seen["body"]["input"] == ["search_document: a", "search_document: b"]


def test_embed_query_uses_query_prefix() -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"embeddings": [[1.0]]})

    assert embed_query("hello", "http://x", "m", client=_client(handler)) == [1.0]
    assert seen["body"]["input"] == ["search_query: hello"]


def test_http_error_becomes_embedding_error() -> None:
    client = _client(lambda r: httpx.Response(500, text="boom"))
    with pytest.raises(EmbeddingError):
        embed_query("hello", "http://x", "m", client=client)


def test_count_mismatch_is_rejected() -> None:
    client = _client(lambda r: httpx.Response(200, json={"embeddings": [[1.0]]}))
    with pytest.raises(EmbeddingError):
        embed_documents(["a", "b"], "http://x", "m", client=client)
