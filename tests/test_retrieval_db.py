"""Database tests. Skipped unless TEST_DATABASE_URL points at a Postgres with pgvector."""

from pathlib import Path

from app import db
from app.config import Settings
from app.ingest import ingest
from app.retrieval import retrieve
from tests.conftest import fake_embed, fake_embed_many


def test_ingest_stores_all_runbooks(conn) -> None:
    count = ingest(conn, Path("docs/runbooks"), Settings(), embedder=fake_embed_many)
    stored = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    sources = conn.execute("SELECT count(DISTINCT source) FROM chunks").fetchone()[0]
    assert stored == count > 8
    assert sources == 8


def test_ingest_twice_does_not_duplicate(conn) -> None:
    first = ingest(conn, Path("docs/runbooks"), Settings(), embedder=fake_embed_many)
    second = ingest(conn, Path("docs/runbooks"), Settings(), embedder=fake_embed_many)
    stored = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    assert first == second == stored


def test_retrieve_returns_top_k_best_first_with_scores(conn) -> None:
    ingest(conn, Path("docs/runbooks"), Settings(), embedder=fake_embed_many)
    results = retrieve(
        conn,
        "VPN error 809 network connection could not be established",
        Settings(),
        embedder=fake_embed,
    )
    assert len(results) == 3
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)
    assert results[0].source == "vpn-troubleshooting.md"
    assert 0.0 < results[0].score <= 1.0001


def test_search_respects_top_k(conn) -> None:
    ingest(conn, Path("docs/runbooks"), Settings(), embedder=fake_embed_many)
    assert len(db.search(conn, fake_embed("printer"), top_k=5)) == 5
