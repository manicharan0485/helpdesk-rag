import pytest

from app.chunking import chunk_markdown

DOC = """# My Runbook

> Disclaimer line that should be ignored.

## First
Step one.
Step two.

## Second
Other topic.

## Empty section

## Third
Last bit.
"""


def test_one_chunk_per_section_and_empty_skipped() -> None:
    chunks = chunk_markdown(DOC, "doc.md")
    assert [c.heading for c in chunks] == ["First", "Second", "Third"]


def test_chunk_text_has_title_heading_and_body() -> None:
    first = chunk_markdown(DOC, "doc.md")[0]
    assert first.text.startswith("My Runbook - First")
    assert "Step two." in first.text


def test_disclaimer_before_first_heading_is_not_indexed() -> None:
    assert not any("Disclaimer" in c.text for c in chunk_markdown(DOC, "doc.md"))


def test_source_and_index_are_set() -> None:
    chunks = chunk_markdown(DOC, "doc.md")
    assert {c.source for c in chunks} == {"doc.md"}
    assert [c.chunk_index for c in chunks] == [0, 1, 2]


def test_long_section_is_split_with_overlap() -> None:
    body = "\n".join(f"Line number {i} of the long section." for i in range(60))
    chunks = chunk_markdown(f"# T\n\n## Long\n{body}", "t.md", max_chars=300, overlap=60)
    assert len(chunks) > 1
    bodies = [c.text.split("\n\n", 1)[1] for c in chunks]
    assert all(len(b) <= 300 for b in bodies)
    # Overlap: the start of each piece repeats the end of the previous one.
    for prev, nxt in zip(bodies, bodies[1:], strict=False):
        assert nxt[:20] in prev
    # Nothing is lost: the last line appears in the final chunk.
    assert "Line number 59" in bodies[-1]


def test_overlap_must_be_smaller_than_max() -> None:
    with pytest.raises(ValueError):
        chunk_markdown(DOC, "doc.md", max_chars=100, overlap=100)


def test_real_runbooks_all_chunk() -> None:
    from pathlib import Path

    files = sorted(Path("docs/runbooks").glob("*.md"))
    assert len(files) == 8
    for path in files:
        assert chunk_markdown(path.read_text(encoding="utf-8"), path.name), path.name
