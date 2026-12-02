"""The question-answering logic: retrieve, apply the guardrail, ask the model, cite sources."""

from collections.abc import Callable
from dataclasses import dataclass, field

from app.agent import run_agent
from app.citations import sanitize_citations
from app.db import RetrievedChunk
from app.llm import ChatClient
from app.prompts import (
    NOT_FOUND_ANSWER,
    SYSTEM_PROMPT,
    SYSTEM_PROMPT_WITH_TOOL,
    build_user_prompt,
)
from app.tools import TOOL_SOURCES, ToolCallRecord, ToolContext

Retriever = Callable[[str], list[RetrievedChunk]]


@dataclass(frozen=True)
class SourceRef:
    """One runbook section that supported the answer."""

    source: str
    heading: str
    score: float


@dataclass(frozen=True)
class AskResult:
    """What /ask returns."""

    answer: str
    sources: list[SourceRef]
    answered_from_runbooks: bool  # False means the "I don't know" guardrail fired
    tool_calls: list[ToolCallRecord] = field(default_factory=list)


def answer_question(
    question: str,
    retrieve: Retriever,
    chat: ChatClient,
    threshold: float,
    user_email: str | None = None,
    tools: ToolContext | None = None,
) -> AskResult:
    """Answer from the runbooks (optionally using a tool), or say "I don't know".

    Guardrail (ADR-007): only chunks scoring at or above `threshold` count as relevant.
    If none do, the fixed not-found answer is returned and the model is never called.

    Tool path (ADR-011): only when the caller is identified (`user_email`) and tools are
    configured. The model then decides whether to call get_device_compliance.
    """
    relevant = [c for c in retrieve(question) if c.score >= threshold]
    if not relevant:
        return AskResult(NOT_FOUND_ANSWER, [], answered_from_runbooks=False)

    records: list[ToolCallRecord] = []
    # Offer the tool only to an identified user, and only when the retrieved runbooks are about
    # device compliance. The model still decides whether to call it (ADR-011).
    offer_tool = (
        bool(user_email) and tools is not None and any(c.source in TOOL_SOURCES for c in relevant)
    )
    if offer_tool and user_email and tools is not None:
        answer, records = run_agent(
            chat,
            SYSTEM_PROMPT_WITH_TOOL,
            build_user_prompt(question, relevant, user_email),
            tools,
            user_email,
        )
    else:
        answer = chat.complete(SYSTEM_PROMPT, build_user_prompt(question, relevant))

    if any(not r.allowed for r in records):
        # A refused lookup ends with the fixed refusal text: no sources, no citations (ADR-014).
        return AskResult(answer, [], answered_from_runbooks=False, tool_calls=records)

    # Second safety layer: the model itself may decide the excerpts do not help. A refusal
    # must not come with sources attached, so report it exactly like the guardrail does.
    if answer.lower().startswith("i don't know"):
        return AskResult(NOT_FOUND_ANSWER, [], answered_from_runbooks=False, tool_calls=records)

    seen: set[tuple[str, str]] = set()
    sources: list[SourceRef] = []
    for chunk in relevant:  # already best-first; keep one entry per section
        key = (chunk.source, chunk.heading)
        if key not in seen:
            seen.add(key)
            sources.append(SourceRef(chunk.source, chunk.heading, round(chunk.score, 3)))
    # Never trust the model's own citations (ADR-013): keep only retrieved files.
    answer = sanitize_citations(answer, list(dict.fromkeys(s.source for s in sources)))
    return AskResult(answer, sources, answered_from_runbooks=True, tool_calls=records)
