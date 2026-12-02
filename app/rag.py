"""The question-answering logic: retrieve, apply the guardrail, ask the model, cite sources."""

from collections.abc import Callable
from dataclasses import dataclass

from app.db import RetrievedChunk
from app.llm import ChatClient
from app.prompts import NOT_FOUND_ANSWER, SYSTEM_PROMPT, build_user_prompt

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


def answer_question(
    question: str, retrieve: Retriever, chat: ChatClient, threshold: float
) -> AskResult:
    """Answer from the runbooks, or say "I don't know" without calling the model.

    Guardrail (ADR-007): only chunks scoring at or above `threshold` count as relevant.
    If none do, the fixed not-found answer is returned and the model is never called.
    """
    relevant = [c for c in retrieve(question) if c.score >= threshold]
    if not relevant:
        return AskResult(NOT_FOUND_ANSWER, [], answered_from_runbooks=False)

    answer = chat.complete(SYSTEM_PROMPT, build_user_prompt(question, relevant))

    # Second safety layer: the model itself may decide the excerpts do not help. A refusal
    # must not come with sources attached, so report it exactly like the guardrail does.
    if answer.lower().startswith("i don't know"):
        return AskResult(NOT_FOUND_ANSWER, [], answered_from_runbooks=False)

    seen: set[tuple[str, str]] = set()
    sources: list[SourceRef] = []
    for chunk in relevant:  # already best-first; keep one entry per section
        key = (chunk.source, chunk.heading)
        if key not in seen:
            seen.add(key)
            sources.append(SourceRef(chunk.source, chunk.heading, round(chunk.score, 3)))
    return AskResult(answer, sources, answered_from_runbooks=True)
