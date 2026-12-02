"""FastAPI application: GET /health and POST /ask.

Run with:  uvicorn app.main:app
"""

import logging
from collections.abc import Generator

import psycopg
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from app import db
from app.config import Settings, get_settings
from app.embeddings import EmbeddingError
from app.llm import ChatClient, LLMError, get_chat_client
from app.rag import Retriever, answer_question
from app.retrieval import retrieve

logger = logging.getLogger("helpdesk")

app = FastAPI(title="helpdesk-rag", version="0.2.0")


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class SourceOut(BaseModel):
    source: str
    heading: str
    score: float


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceOut]
    answered_from_runbooks: bool


class HealthResponse(BaseModel):
    status: str
    database: bool
    llm_provider: str


def get_conn(settings: Settings = Depends(get_settings)) -> Generator[psycopg.Connection]:
    """Open a database connection for one request and close it afterwards."""
    conn = db.connect(settings.database_url)
    try:
        yield conn
    finally:
        conn.close()


def get_chat(settings: Settings = Depends(get_settings)) -> ChatClient:
    """The chat client for the configured provider."""
    return get_chat_client(settings)


def get_retriever(
    conn: psycopg.Connection = Depends(get_conn), settings: Settings = Depends(get_settings)
) -> Retriever:
    """A function question -> top-k chunks. Tests replace this to avoid Ollama and Postgres."""
    return lambda question: retrieve(conn, question, settings)


@app.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Report whether the API is up and the database is reachable."""
    try:
        with psycopg.connect(settings.database_url, connect_timeout=3) as conn:
            conn.execute("SELECT 1")
        database_ok = True
    except psycopg.Error:
        database_ok = False
    return HealthResponse(
        status="ok" if database_ok else "degraded",
        database=database_ok,
        llm_provider=settings.llm_provider,
    )


@app.post("/ask", response_model=AskResponse)
def ask(
    request: AskRequest,
    retriever: Retriever = Depends(get_retriever),
    chat: ChatClient = Depends(get_chat),
    settings: Settings = Depends(get_settings),
) -> AskResponse:
    """Answer an employee question from the runbooks, with sources."""
    try:
        result = answer_question(request.question, retriever, chat, settings.similarity_threshold)
    except (EmbeddingError, LLMError, psycopg.Error) as exc:
        # Log the detail for the operator; give the caller a generic message.
        logger.error("ask failed: %s", exc)
        raise HTTPException(
            status_code=503, detail="The assistant is temporarily unavailable."
        ) from exc
    return AskResponse(
        answer=result.answer,
        sources=[
            SourceOut(source=s.source, heading=s.heading, score=s.score) for s in result.sources
        ],
        answered_from_runbooks=result.answered_from_runbooks,
    )
