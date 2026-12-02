"""Evaluate retrieval and the "I don't know" behaviour against eval/questions.yaml.

Examples (run from the repo root):
    python -m eval.run_eval                         # retrieval only, no LLM, fast
    python -m eval.run_eval --with-llm --output eval/results.md
    python -m eval.run_eval --sweep                 # try chunk sizes / overlaps / top-k
"""

from __future__ import annotations

import argparse
import datetime
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import yaml

from app import db
from app.config import Settings, get_settings
from app.db import RetrievedChunk
from app.embeddings import embed_documents, embed_query, embed_raw
from app.ingest import ingest
from app.llm import ChatClient, LLMError, get_chat_client
from app.rag import answer_question

MAX_K = 5  # retrieve this many once; smaller top-k values are slices of it


# --------------------------------------------------------------------------- questions


@dataclass(frozen=True)
class Question:
    """One evaluation question. expected_source None means "not covered"."""

    id: str
    text: str
    expected_source: str | None
    expected_section: str | None = None

    @property
    def covered(self) -> bool:
        return self.expected_source is not None


def load_questions(path: Path) -> list[Question]:
    """Read and validate the questions file."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    questions: list[Question] = []
    for item in data["questions"]:
        if "id" not in item or "question" not in item or "expected_source" not in item:
            raise ValueError(f"Question is missing id/question/expected_source: {item}")
        questions.append(
            Question(
                id=item["id"],
                text=item["question"],
                expected_source=item["expected_source"],
                expected_section=item.get("expected_section"),
            )
        )
    if len({q.id for q in questions}) != len(questions):
        raise ValueError("Duplicate question ids")
    return questions


# --------------------------------------------------------------------------- retrieval


@dataclass(frozen=True)
class RetrievalRecord:
    """What retrieval returned for one question, and how long it took."""

    question: Question
    results: list[RetrievedChunk]  # best first, up to MAX_K
    seconds: float

    @property
    def top_score(self) -> float:
        return self.results[0].score if self.results else 0.0


def run_retrieval(
    conn,
    questions: list[Question],
    embed: Callable[[str], list[float]],
) -> list[RetrievalRecord]:
    """Retrieve MAX_K chunks for every question, timing embedding + search together."""
    records = []
    for q in questions:
        start = time.perf_counter()
        results = db.search(conn, embed(q.text), MAX_K)
        records.append(RetrievalRecord(q, results, time.perf_counter() - start))
    return records


def source_hit(record: RetrievalRecord, k: int) -> bool:
    """Is the expected runbook among the top-k chunks?"""
    return any(r.source == record.question.expected_source for r in record.results[:k])


def section_hit(record: RetrievalRecord, k: int) -> bool:
    """Is the expected section (right runbook AND right heading) among the top-k chunks?"""
    expected = record.question.expected_section
    if expected is None:
        return source_hit(record, k)
    return any(
        r.source == record.question.expected_source and expected.lower() in r.heading.lower()
        for r in record.results[:k]
    )


@dataclass(frozen=True)
class RetrievalMetrics:
    """Retrieval quality at a given top-k and threshold."""

    k: int
    threshold: float
    n_covered: int
    n_uncovered: int
    source_hit_at_1: float  # expected runbook is the top result
    source_hit_at_k: float  # expected runbook is in the top-k
    section_hit_at_k: float  # expected section is in the top-k
    covered_false_reject: float  # covered questions the guardrail would wrongly reject
    uncovered_rejected: float  # uncovered questions the guardrail correctly rejects
    avg_retrieval_seconds: float


def _rate(flags: list[bool]) -> float:
    return sum(flags) / len(flags) if flags else 0.0


def compute_retrieval_metrics(
    records: list[RetrievalRecord], k: int, threshold: float
) -> RetrievalMetrics:
    """Score retrieval. The guardrail rejects a question when its best score < threshold."""
    covered = [r for r in records if r.question.covered]
    uncovered = [r for r in records if not r.question.covered]
    return RetrievalMetrics(
        k=k,
        threshold=threshold,
        n_covered=len(covered),
        n_uncovered=len(uncovered),
        source_hit_at_1=_rate([source_hit(r, 1) for r in covered]),
        source_hit_at_k=_rate([source_hit(r, k) for r in covered]),
        section_hit_at_k=_rate([section_hit(r, k) for r in covered]),
        covered_false_reject=_rate([r.top_score < threshold for r in covered]),
        uncovered_rejected=_rate([r.top_score < threshold for r in uncovered]),
        avg_retrieval_seconds=statistics.mean(r.seconds for r in records) if records else 0.0,
    )


# --------------------------------------------------------------------------- threshold


@dataclass(frozen=True)
class ThresholdAdvice:
    """A cut-off chosen from measured best-chunk scores."""

    threshold: float
    covered_pass: float  # share of covered questions that score >= threshold
    uncovered_reject: float  # share of uncovered questions that score < threshold
    min_covered: float  # lowest best-score among covered questions
    max_uncovered: float  # highest best-score among uncovered questions

    @property
    def margin(self) -> float:
        """Gap between the weakest covered score and the strongest uncovered score.
        Positive = a clean cut-off exists; negative = the two groups overlap."""
        return self.min_covered - self.max_uncovered


def recommend_threshold(covered: list[float], uncovered: list[float]) -> ThresholdAdvice:
    """Pick the cut-off that best separates covered from uncovered best-scores.

    Candidates are midpoints between neighbouring measured scores. We maximise the average
    of (covered kept) and (uncovered rejected). Ties pick the middle of the tied range.
    """
    if not covered or not uncovered:
        raise ValueError("Need at least one covered and one uncovered score")
    scores = sorted(set(covered + uncovered))
    candidates = [(a + b) / 2 for a, b in zip(scores, scores[1:], strict=False)]
    if not candidates:
        candidates = [scores[0]]

    def balanced(cut: float) -> float:
        return (_rate([s >= cut for s in covered]) + _rate([s < cut for s in uncovered])) / 2

    best = max(balanced(c) for c in candidates)
    tied = [c for c in candidates if abs(balanced(c) - best) < 1e-9]
    cut = tied[len(tied) // 2]
    return ThresholdAdvice(
        threshold=round(cut, 3),
        covered_pass=_rate([s >= cut for s in covered]),
        uncovered_reject=_rate([s < cut for s in uncovered]),
        min_covered=min(covered),
        max_uncovered=max(uncovered),
    )


def advise(records: list[RetrievalRecord]) -> ThresholdAdvice:
    return recommend_threshold(
        [r.top_score for r in records if r.question.covered],
        [r.top_score for r in records if not r.question.covered],
    )


# --------------------------------------------------------------------------- full answers


@dataclass(frozen=True)
class AnswerRecord:
    """End-to-end result for one question (retrieval + guardrail + model)."""

    question: Question
    answered: bool  # False = the system said "I don't know"
    answer: str
    sources: list[str]  # runbook files returned as sources
    llm_seconds: float
    retrieval_seconds: float
    error: str | None = None

    @property
    def total_seconds(self) -> float:
        return self.retrieval_seconds + self.llm_seconds

    @property
    def cites_expected_in_text(self) -> bool:
        """Did the answer text itself name the expected runbook file?"""
        expected = self.question.expected_source
        return bool(expected) and expected in self.answer

    @property
    def correct(self) -> bool:
        """Covered: answered with the right runbook as a source. Uncovered: said "I don't know"."""
        if self.error:
            return False
        if self.question.covered:
            return self.answered and self.question.expected_source in self.sources
        return not self.answered


def run_answers(
    records: list[RetrievalRecord], k: int, threshold: float, chat: ChatClient
) -> list[AnswerRecord]:
    """Run the full pipeline for each question, reusing the retrieval already done."""
    out = []
    for rec in records:
        start = time.perf_counter()
        try:
            result = answer_question(
                rec.question.text, lambda _q, r=rec: r.results[:k], chat, threshold
            )
            out.append(
                AnswerRecord(
                    rec.question,
                    result.answered_from_runbooks,
                    result.answer,
                    [s.source for s in result.sources],
                    time.perf_counter() - start,
                    rec.seconds,
                )
            )
        except LLMError as exc:
            out.append(
                AnswerRecord(
                    rec.question, False, "", [], time.perf_counter() - start, rec.seconds, str(exc)
                )
            )
    return out


@dataclass(frozen=True)
class AnswerMetrics:
    """End-to-end quality."""

    covered_answered: float  # covered questions that got an answer (not "I don't know")
    covered_correct: float  # ...with the right runbook as a source
    covered_cited_in_text: float  # ...and the answer text names the right file
    uncovered_not_found: float  # uncovered questions correctly answered "I don't know"
    avg_total_seconds: float
    errors: int


def compute_answer_metrics(answers: list[AnswerRecord]) -> AnswerMetrics:
    covered = [a for a in answers if a.question.covered]
    uncovered = [a for a in answers if not a.question.covered]
    answered_covered = [a for a in covered if a.answered]
    return AnswerMetrics(
        covered_answered=_rate([a.answered for a in covered]),
        covered_correct=_rate([a.correct for a in covered]),
        covered_cited_in_text=_rate([a.cites_expected_in_text for a in answered_covered]),
        uncovered_not_found=_rate([a.correct for a in uncovered]),
        avg_total_seconds=statistics.mean(a.total_seconds for a in answers) if answers else 0.0,
        errors=sum(1 for a in answers if a.error),
    )


# --------------------------------------------------------------------------- report


def pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def render_report(
    settings: Settings,
    records: list[RetrievalRecord],
    k: int,
    threshold: float,
    answers: list[AnswerRecord] | None,
    title: str,
) -> str:
    """Build the Markdown report."""
    rm = compute_retrieval_metrics(records, k, threshold)
    advice = advise(records)
    lines = [
        f"# {title}",
        "",
        f"Generated {datetime.datetime.now():%Y-%m-%d %H:%M}. "
        f"{rm.n_covered} covered + {rm.n_uncovered} uncovered questions.",
        "",
        "## Configuration",
        "",
        "| Setting | Value |",
        "|---|---|",
        f"| Chunk max chars / overlap | {settings.chunk_max_chars} / {settings.chunk_overlap_chars} |",
        f"| Top-k | {k} |",
        f"| Similarity threshold | {threshold} |",
        f"| Embedding model | {settings.ollama_embed_model} |",
        f"| Chat model | {settings.ollama_chat_model if settings.llm_provider == 'ollama' else settings.anthropic_model} "
        f"({settings.llm_provider}){'' if answers else ' - not used in this run'} |",
        "",
        "## Results",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Retrieval hit rate, top-1 (right runbook is first) | {pct(rm.source_hit_at_1)} |",
        f"| Retrieval hit rate, top-{k} (right runbook in results) | {pct(rm.source_hit_at_k)} |",
        f"| Section hit rate, top-{k} (right section in results) | {pct(rm.section_hit_at_k)} |",
        f"| Guardrail correctly rejects uncovered questions | {pct(rm.uncovered_rejected)} |",
        f"| Guardrail wrongly rejects covered questions | {pct(rm.covered_false_reject)} |",
        f"| Avg retrieval latency | {rm.avg_retrieval_seconds * 1000:.0f} ms |",
    ]
    if answers:
        am = compute_answer_metrics(answers)
        lines += [
            f"| **End-to-end:** covered questions answered | {pct(am.covered_answered)} |",
            f"| End-to-end: covered answered with the right runbook as source | {pct(am.covered_correct)} |",
            f"| End-to-end: answer text names the right runbook file | {pct(am.covered_cited_in_text)} |",
            f'| **End-to-end: correct "I don\'t know" rate (uncovered)** | {pct(am.uncovered_not_found)} |',
            f"| Avg end-to-end latency | {am.avg_total_seconds:.1f} s |",
            f"| Errors | {am.errors} |",
        ]
    lines += [
        "",
        "## Threshold analysis (best score per question)",
        "",
        f"- Lowest covered best-score: **{advice.min_covered:.3f}**",
        f"- Highest uncovered best-score: **{advice.max_uncovered:.3f}**",
        f"- Margin: **{advice.margin:+.3f}** "
        f"({'a clean cut-off exists' if advice.margin > 0 else 'groups overlap: no perfect cut-off'})",
        f"- Best cut-off from these scores: **{advice.threshold}** "
        f"(keeps {pct(advice.covered_pass)} of covered, rejects {pct(advice.uncovered_reject)} of uncovered)",
        "",
        "## Per question",
        "",
    ]
    header = "| id | expected | top-1 result | score | src hit | sec hit |"
    sep = "|---|---|---|---|---|---|"
    if answers:
        header += " answered | correct |"
        sep += "---|---|"
    lines += [header, sep]
    by_id = {a.question.id: a for a in answers} if answers else {}
    for rec in records:
        q = rec.question
        top = f"{rec.results[0].source} :: {rec.results[0].heading[:40]}" if rec.results else "-"
        expected = q.expected_source or "(not covered)"
        row = (
            f"| {q.id} | {expected} | {top} | {rec.top_score:.3f} | "
            f"{'yes' if q.covered and source_hit(rec, k) else ('-' if not q.covered else 'NO')} | "
            f"{'yes' if q.covered and section_hit(rec, k) else ('-' if not q.covered else 'NO')} |"
        )
        if answers:
            a = by_id[q.id]
            row += f" {'yes' if a.answered else 'no'} | {'yes' if a.correct else 'NO'} |"
        lines.append(row)
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- orchestration


def make_embedders(settings: Settings, use_prefixes: bool):
    """Return (document embedder, query embedder), with or without nomic task prefixes."""
    base, model = settings.ollama_base_url, settings.ollama_embed_model
    if use_prefixes:
        return (
            partial(embed_documents, base_url=base, model=model),
            lambda q: embed_query(q, base, model),
        )
    return (
        partial(embed_raw, base_url=base, model=model),
        lambda q: embed_raw([q], base, model)[0],
    )


def reingest(conn, settings: Settings, doc_embedder) -> int:
    return ingest(conn, Path("docs/runbooks"), settings, embedder=doc_embedder)


def run_sweep(base: Settings, questions: list[Question], database_url: str, output: Path) -> None:
    """Try combinations of chunk size, overlap, top-k and prefixes; print and save a table."""
    conn = db.connect(database_url)
    rows = []
    for use_prefixes in (True, False):
        doc_embed, query_embed = make_embedders(base, use_prefixes)
        query_cache = {q.text: query_embed(q.text) for q in questions}
        for chunk_max in (300, 500, 800, 1200):
            for overlap in (0, 100, 200):
                if overlap >= chunk_max:
                    continue
                settings = base.model_copy(
                    update={"chunk_max_chars": chunk_max, "chunk_overlap_chars": overlap}
                )
                n_chunks = reingest(conn, settings, doc_embed)
                records = run_retrieval(conn, questions, query_cache.__getitem__)
                advice = advise(records)
                for k in (1, 3, 5):
                    m = compute_retrieval_metrics(records, k, advice.threshold)
                    rows.append((use_prefixes, chunk_max, overlap, n_chunks, k, m, advice))
                    print(
                        f"prefix={use_prefixes!s:5} chunk={chunk_max:4} ov={overlap:3} "
                        f"chunks={n_chunks:3} k={k} src@k={pct(m.source_hit_at_k)} "
                        f"sec@k={pct(m.section_hit_at_k)} margin={advice.margin:+.3f}",
                        flush=True,
                    )
    lines = [
        "# Tuning sweep (retrieval only)",
        "",
        f"Generated {datetime.datetime.now():%Y-%m-%d %H:%M}. Embedding model: {base.ollama_embed_model}.",
        "`margin` = lowest covered best-score minus highest uncovered best-score (bigger is a safer threshold).",
        "",
        "| prefixes | chunk max | overlap | chunks | top-k | src hit@k | section hit@k | margin | best cut-off |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for use_prefixes, chunk_max, overlap, n_chunks, k, m, adv in rows:
        lines.append(
            f"| {'yes' if use_prefixes else 'no'} | {chunk_max} | {overlap} | {n_chunks} | {k} | "
            f"{pct(m.source_hit_at_k)} | {pct(m.section_hit_at_k)} | {adv.margin:+.3f} | {adv.threshold} |"
        )
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved {output}")


def check_gates(
    metrics: RetrievalMetrics, min_hit_at_k: float | None, max_false_reject: float | None
) -> list[str]:
    """Return a message per failed quality gate (empty list = all gates pass). Used by CI."""
    failures: list[str] = []
    if min_hit_at_k is not None and metrics.source_hit_at_k < min_hit_at_k:
        failures.append(f"source hit@k {metrics.source_hit_at_k:.0%} < required {min_hit_at_k:.0%}")
    if max_false_reject is not None and metrics.covered_false_reject > max_false_reject:
        failures.append(
            f"guardrail false-reject {metrics.covered_false_reject:.0%} > allowed {max_false_reject:.0%}"
        )
    return failures


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate helpdesk-rag.")
    parser.add_argument("--questions", type=Path, default=Path("eval/questions.yaml"))
    parser.add_argument("--output", type=Path, default=None, help="Write the Markdown report here")
    parser.add_argument("--title", default="Evaluation results")
    parser.add_argument("--with-llm", action="store_true", help="Also run the full answer pipeline")
    parser.add_argument(
        "--reingest", action="store_true", help="Re-ingest runbooks with these settings first"
    )
    parser.add_argument("--sweep", action="store_true", help="Run the tuning sweep instead")
    parser.add_argument(
        "--no-prefix", action="store_true", help="Embed without nomic task prefixes"
    )
    parser.add_argument("--chunk-max", type=int)
    parser.add_argument("--overlap", type=int)
    parser.add_argument("--top-k", type=int)
    parser.add_argument("--threshold", type=float)
    parser.add_argument("--database-url", default=None)
    parser.add_argument(
        "--min-hit-at-k", type=float, help="Exit with an error if source hit@k is below this"
    )
    parser.add_argument(
        "--max-false-reject",
        type=float,
        help="Exit with an error if the guardrail wrongly rejects more than this share of covered questions",
    )
    args = parser.parse_args()

    settings = get_settings()
    overrides = {
        key: value
        for key, value in {
            "chunk_max_chars": args.chunk_max,
            "chunk_overlap_chars": args.overlap,
            "top_k": args.top_k,
            "similarity_threshold": args.threshold,
        }.items()
        if value is not None
    }
    settings = settings.model_copy(update=overrides)
    questions = load_questions(args.questions)

    if args.sweep:
        url = args.database_url or settings.test_database_url
        if not url:
            raise SystemExit("Sweep re-ingests data: set TEST_DATABASE_URL or pass --database-url")
        run_sweep(settings, questions, url, args.output or Path("eval/sweep_results.md"))
        return

    conn = db.connect(args.database_url or settings.database_url)
    doc_embed, query_embed = make_embedders(settings, not args.no_prefix)
    if args.reingest:
        print(f"Re-ingested {reingest(conn, settings, doc_embed)} chunks", flush=True)
    records = run_retrieval(conn, questions, query_embed)
    answers = None
    if args.with_llm:
        answers = run_answers(
            records, settings.top_k, settings.similarity_threshold, get_chat_client(settings)
        )
    report = render_report(
        settings, records, settings.top_k, settings.similarity_threshold, answers, args.title
    )
    print(report)
    if args.output:
        args.output.write_text(report, encoding="utf-8")
        print(f"Saved {args.output}")
    metrics = compute_retrieval_metrics(records, settings.top_k, settings.similarity_threshold)
    failures = check_gates(metrics, args.min_hit_at_k, args.max_false_reject)
    if failures:
        raise SystemExit("EVAL GATE FAILED: " + "; ".join(failures))


if __name__ == "__main__":
    main()
