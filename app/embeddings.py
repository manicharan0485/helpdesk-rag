"""Turn text into vectors using Ollama's embedding endpoint."""

import httpx

# nomic-embed-text is trained with these prefixes: documents and questions are embedded
# differently so a question lands close to the passage that answers it.
DOCUMENT_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


class EmbeddingError(RuntimeError):
    """Raised when Ollama cannot produce embeddings (not running, model missing, ...)."""


def _embed(
    texts: list[str], base_url: str, model: str, client: httpx.Client | None
) -> list[list[float]]:
    owns_client = client is None
    client = client or httpx.Client(timeout=120)
    try:
        response = client.post(f"{base_url}/api/embed", json={"model": model, "input": texts})
        response.raise_for_status()
        embeddings = response.json()["embeddings"]
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise EmbeddingError(f"Ollama embedding call failed: {exc}") from exc
    finally:
        if owns_client:
            client.close()
    if len(embeddings) != len(texts):
        raise EmbeddingError("Ollama returned a different number of vectors than texts")
    return embeddings


def embed_raw(
    texts: list[str], base_url: str, model: str, client: httpx.Client | None = None
) -> list[list[float]]:
    """Embed texts exactly as given, with no task prefix (used by the evaluation to test
    whether the prefixes help, ADR-008)."""
    return _embed(texts, base_url, model, client)


def embed_documents(
    texts: list[str], base_url: str, model: str, client: httpx.Client | None = None
) -> list[list[float]]:
    """Embed runbook chunks (adds the document prefix)."""
    return _embed([DOCUMENT_PREFIX + t for t in texts], base_url, model, client)


def embed_query(
    question: str, base_url: str, model: str, client: httpx.Client | None = None
) -> list[float]:
    """Embed one user question (adds the query prefix)."""
    return _embed([QUERY_PREFIX + question], base_url, model, client)[0]
