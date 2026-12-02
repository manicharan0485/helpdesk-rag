"""PostgreSQL + pgvector storage and similarity search."""

from dataclasses import dataclass

import psycopg
from pgvector.psycopg import register_vector

from app.chunking import Chunk
from app.config import EMBEDDING_DIM


@dataclass(frozen=True)
class RetrievedChunk:
    """A stored chunk returned by a search, with its similarity to the question."""

    source: str
    heading: str
    text: str
    score: float  # cosine similarity: 1.0 = identical direction, 0 = unrelated


def connect(database_url: str) -> psycopg.Connection:
    """Open a connection, make sure the vector extension exists, and register the vector type."""
    # connect_timeout: fail after 10 s instead of hanging forever (see ADR-008).
    conn = psycopg.connect(database_url, autocommit=True, connect_timeout=10)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    return conn


def init_schema(conn: psycopg.Connection) -> None:
    """Create the chunks table if it does not exist."""
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS chunks (
            id          SERIAL PRIMARY KEY,
            source      TEXT NOT NULL,
            heading     TEXT NOT NULL,
            chunk_index INTEGER NOT NULL,
            content     TEXT NOT NULL,
            embedding   vector({EMBEDDING_DIM}) NOT NULL
        )
        """
    )


def clear_chunks(conn: psycopg.Connection) -> None:
    """Delete all chunks so ingestion can be re-run cleanly."""
    conn.execute("TRUNCATE chunks RESTART IDENTITY")


def insert_chunks(
    conn: psycopg.Connection, chunks: list[Chunk], embeddings: list[list[float]]
) -> None:
    """Store chunks together with their vectors."""
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings must have the same length")
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO chunks (source, heading, chunk_index, content, embedding)"
            " VALUES (%s, %s, %s, %s, %s)",
            [
                (c.source, c.heading, c.chunk_index, c.text, emb)
                for c, emb in zip(chunks, embeddings, strict=True)
            ],
        )


def search(
    conn: psycopg.Connection, query_embedding: list[float], top_k: int
) -> list[RetrievedChunk]:
    """Return the top_k most similar chunks, best first.

    pgvector's `<=>` operator is cosine *distance*; similarity is 1 minus that.
    """
    rows = conn.execute(
        "SELECT source, heading, content, 1 - (embedding <=> %s::vector) AS score"
        " FROM chunks ORDER BY embedding <=> %s::vector LIMIT %s",
        (query_embedding, query_embedding, top_k),
    ).fetchall()
    return [RetrievedChunk(src, head, text, float(score)) for src, head, text, score in rows]
