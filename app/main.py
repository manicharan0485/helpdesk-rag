"""FastAPI application: GET /health and POST /ask.

Run with:  uvicorn app.main:app
"""

import logging
from collections.abc import Generator
from pathlib import Path

import psycopg
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app import db
from app.config import Settings, get_settings
from app.embeddings import EmbeddingError
from app.llm import ChatClient, LLMError, get_chat_client
from app.rag import Retriever, answer_question
from app.retrieval import retrieve
from app.tools import ToolCallLog, ToolContext

logger = logging.getLogger("helpdesk")

app = FastAPI(title="helpdesk-rag", version="0.3.0")

# Allow the Vite dev server (npm run dev) to call the API. In Docker the browser talks to nginx on
# the same origin, so no CORS is needed there. Only these exact origins, no wildcard.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    # DEMO ONLY: in production this must come from the signed-in session (SSO token), never
    # from the request body, otherwise anyone could claim to be anyone. See ADR-011.
    user_email: str | None = Field(
        default=None, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )


class SourceOut(BaseModel):
    source: str
    heading: str
    score: float


class ToolCallOut(BaseModel):
    tool: str
    arguments: dict
    allowed: bool
    result: dict


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceOut]
    answered_from_runbooks: bool
    tool_calls: list[ToolCallOut] = []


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


def get_tools(settings: Settings = Depends(get_settings)) -> ToolContext:
    """Tool configuration: where the mock data is and where tool calls are logged."""
    return ToolContext(Path(settings.devices_path), ToolCallLog(Path(settings.tool_log_path)))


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
    tools: ToolContext = Depends(get_tools),
    settings: Settings = Depends(get_settings),
) -> AskResponse:
    """Answer an employee question from the runbooks, with sources.

    If `user_email` is given the assistant may also look up that employee's device status.
    """
    try:
        result = answer_question(
            request.question,
            retriever,
            chat,
            settings.similarity_threshold,
            user_email=request.user_email,
            tools=tools,
        )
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
        tool_calls=[
            ToolCallOut(tool=t.tool, arguments=t.arguments, allowed=t.allowed, result=t.result)
            for t in result.tool_calls
        ],
    )
