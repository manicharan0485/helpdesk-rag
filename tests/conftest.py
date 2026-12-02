"""Shared test helpers."""

import hashlib
import math
import re

import pytest

from app import db
from app.config import EMBEDDING_DIM, Settings


def fake_embed(text: str) -> list[float]:
    """Deterministic stand-in for Ollama: a hashed bag of words, length-normalised.

    Texts sharing words get similar vectors, which is enough to test search ordering
    without needing a model. It says nothing about real-model quality.
    """
    vec = [0.0] * EMBEDDING_DIM
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        index = int(hashlib.md5(word.encode()).hexdigest(), 16) % EMBEDDING_DIM
        vec[index] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def fake_embed_many(texts: list[str]) -> list[list[float]]:
    """Fake document embedder (strips nothing; prefixes are added only by the real one)."""
    return [fake_embed(t) for t in texts]


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """URL of the throwaway test database, or skip database tests if not configured."""
    url = Settings().test_database_url
    if not url:
        pytest.skip("TEST_DATABASE_URL not set; skipping database tests")
    return url


@pytest.fixture
def conn(test_database_url):
    """A connection to the test database with a fresh, empty chunks table."""
    connection = db.connect(test_database_url)
    db.init_schema(connection)
    db.clear_chunks(connection)
    yield connection
    connection.close()
