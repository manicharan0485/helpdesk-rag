from pathlib import Path

import pytest

from app.db import RetrievedChunk
from eval.run_eval import (
    AnswerRecord,
    Question,
    RetrievalRecord,
    check_gates,
    compute_answer_metrics,
    compute_retrieval_metrics,
    load_questions,
    recommend_threshold,
    section_hit,
    source_hit,
)


def chunk(source: str, heading: str, score: float) -> RetrievedChunk:
    return RetrievedChunk(source, heading, "text", score)


def covered_q(source: str = "a.md", section: str | None = "Fix it") -> Question:
    return Question("q", "question", source, section)


UNCOVERED = Question("u", "off topic", None)


def test_questions_file_has_20_covered_and_4_uncovered_and_valid_sources() -> None:
    questions = load_questions(Path("eval/questions.yaml"))
    covered = [q for q in questions if q.covered]
    assert len(covered) == 20
    assert len(questions) - len(covered) == 4
    for q in covered:
        assert (Path("docs/runbooks") / q.expected_source).exists(), q.id


@pytest.mark.parametrize("path", ["eval/questions.yaml", "eval/holdout.yaml"])
def test_expected_sections_exist_in_the_runbooks(path: str) -> None:
    """Guards against typos in expected_section, which would silently hide real hits."""
    for q in load_questions(Path(path)):
        if q.covered and q.expected_section:
            text = (Path("docs/runbooks") / q.expected_source).read_text(encoding="utf-8")
            headings = [ln[3:] for ln in text.splitlines() if ln.startswith("## ")]
            assert any(q.expected_section.lower() in h.lower() for h in headings), q.id


def test_source_and_section_hit_respect_k() -> None:
    rec = RetrievalRecord(
        covered_q(),
        [chunk("b.md", "Other", 0.9), chunk("a.md", "Fix it now", 0.8)],
        0.01,
    )
    assert not source_hit(rec, 1)
    assert source_hit(rec, 2)
    assert not section_hit(rec, 1)
    assert section_hit(rec, 2)


def test_right_source_wrong_section_is_a_source_hit_but_not_a_section_hit() -> None:
    rec = RetrievalRecord(covered_q(), [chunk("a.md", "Unrelated heading", 0.9)], 0.01)
    assert source_hit(rec, 1)
    assert not section_hit(rec, 1)


def test_retrieval_metrics() -> None:
    records = [
        RetrievalRecord(covered_q(), [chunk("a.md", "Fix it", 0.8)], 0.1),  # hit, kept
        RetrievalRecord(covered_q(), [chunk("b.md", "x", 0.5)], 0.1),  # miss, wrongly rejected
        RetrievalRecord(UNCOVERED, [chunk("a.md", "x", 0.4)], 0.1),  # correctly rejected
        RetrievalRecord(UNCOVERED, [chunk("a.md", "x", 0.7)], 0.1),  # wrongly passes
    ]
    m = compute_retrieval_metrics(records, k=1, threshold=0.6)
    assert (m.n_covered, m.n_uncovered) == (2, 2)
    assert m.source_hit_at_k == 0.5
    assert m.covered_false_reject == 0.5
    assert m.uncovered_rejected == 0.5


def test_threshold_clean_separation_picks_midpoint() -> None:
    advice = recommend_threshold(covered=[0.8, 0.9, 0.7], uncovered=[0.5, 0.4])
    assert advice.threshold == pytest.approx(0.6)
    assert advice.margin == pytest.approx(0.2)
    assert advice.covered_pass == 1.0
    assert advice.uncovered_reject == 1.0


def test_threshold_overlap_reports_negative_margin() -> None:
    advice = recommend_threshold(covered=[0.8, 0.6], uncovered=[0.7, 0.4])
    assert advice.margin < 0
    assert advice.covered_pass < 1.0 or advice.uncovered_reject < 1.0


def test_threshold_needs_both_groups() -> None:
    with pytest.raises(ValueError):
        recommend_threshold([0.8], [])


def answer(q: Question, answered: bool, text: str = "", sources=(), error=None) -> AnswerRecord:
    return AnswerRecord(q, answered, text, list(sources), 2.0, 0.5, error)


def test_answer_metrics() -> None:
    cq = covered_q("a.md")
    answers = [
        answer(cq, True, "Do this [a.md]", ["a.md"]),  # correct and cited
        answer(cq, True, "Do this", ["a.md"]),  # correct, not cited in text
        answer(cq, False),  # false refusal
        answer(cq, True, "x", ["wrong.md"]),  # answered, wrong source
        answer(UNCOVERED, False),  # correct refusal
        answer(UNCOVERED, True, "made up", ["a.md"]),  # hallucinated answer
    ]
    m = compute_answer_metrics(answers)
    assert m.covered_answered == 0.75
    assert m.covered_correct == 0.5
    assert m.covered_cited_in_text == pytest.approx(1 / 3)
    assert m.uncovered_not_found == 0.5
    assert m.avg_total_seconds == 2.5


def test_error_counts_as_incorrect() -> None:
    a = answer(UNCOVERED, False, error="boom")
    assert not a.correct
    assert compute_answer_metrics([a]).errors == 1


def _metrics(hit_at_k: float, false_reject: float):
    """Build metrics from two covered questions' worth of fake records is overkill; use a stub."""
    from eval.run_eval import RetrievalMetrics

    return RetrievalMetrics(
        k=3,
        threshold=0.6,
        n_covered=20,
        n_uncovered=4,
        source_hit_at_1=hit_at_k,
        source_hit_at_k=hit_at_k,
        section_hit_at_k=hit_at_k,
        covered_false_reject=false_reject,
        uncovered_rejected=0.0,
        avg_retrieval_seconds=0.1,
    )


def test_gates_pass_when_metrics_meet_the_limits() -> None:
    assert check_gates(_metrics(1.0, 0.0), 0.9, 0.05) == []


def test_gates_fail_with_a_message_per_problem() -> None:
    failures = check_gates(_metrics(0.8, 0.10), 0.9, 0.05)
    assert len(failures) == 2
    assert "hit@k" in failures[0] and "false-reject" in failures[1]


def test_gates_are_skipped_when_no_limit_is_given() -> None:
    assert check_gates(_metrics(0.0, 1.0), None, None) == []
