"""Load runbooks, chunk them, embed the chunks and store them in the database.

Run with:  python -m app.ingest
"""

import argparse
from collections.abc import Callable
from pathlib import Path

import psycopg

from app import db
from app.chunking import Chunk, chunk_markdown
from app.config import Settings, get_settings
from app.embeddings import embed_documents

DocEmbedder = Callable[[list[str]], list[list[float]]]


def load_chunks(runbook_dir: Path, settings: Settings) -> list[Chunk]:
    """Read every .md file in the folder and chunk it. Files are sorted for stable output."""
    chunks: list[Chunk] = []
    for path in sorted(runbook_dir.glob("*.md")):
        markdown = path.read_text(encoding="utf-8")
        chunks.extend(
            chunk_markdown(
                markdown,
                source=path.name,
                max_chars=settings.chunk_max_chars,
                overlap=settings.chunk_overlap_chars,
            )
        )
    return chunks


def ingest(
    conn: psycopg.Connection,
    runbook_dir: Path,
    settings: Settings | None = None,
    embedder: DocEmbedder | None = None,
) -> int:
    """Replace everything in the chunks table with the current runbooks. Returns chunk count."""
    settings = settings or get_settings()
    if embedder is None:

        def embedder(texts: list[str]) -> list[list[float]]:
            return embed_documents(texts, settings.ollama_base_url, settings.ollama_embed_model)

    chunks = load_chunks(runbook_dir, settings)
    if not chunks:
        raise ValueError(f"No chunks found in {runbook_dir}")
    embeddings = embedder([c.text for c in chunks])
    db.init_schema(conn)
    db.clear_chunks(conn)
    db.insert_chunks(conn, chunks, embeddings)
    return len(chunks)


def main() -> None:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description="Ingest runbooks into pgvector.")
    parser.add_argument("--dir", type=Path, default=Path("docs/runbooks"))
    args = parser.parse_args()
    settings = get_settings()
    conn = db.connect(settings.database_url)
    count = ingest(conn, args.dir, settings)
    print(f"Ingested {count} chunks from {args.dir}")


if __name__ == "__main__":
    main()
