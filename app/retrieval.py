"""Find the runbook chunks most relevant to a question."""

from collections.abc import Callable

import psycopg

from app import db
from app.config import Settings, get_settings
from app.embeddings import embed_query

QueryEmbedder = Callable[[str], list[float]]


def retrieve(
    conn: psycopg.Connection,
    question: str,
    settings: Settings | None = None,
    embedder: QueryEmbedder | None = None,
) -> list[db.RetrievedChunk]:
    """Embed the question and return the top-k chunks with similarity scores.

    `embedder` can be replaced in tests so they do not need Ollama running.
    """
    settings = settings or get_settings()
    if embedder is None:

        def embedder(q: str) -> list[float]:
            return embed_query(q, settings.ollama_base_url, settings.ollama_embed_model)

    return db.search(conn, embedder(question), settings.top_k)
