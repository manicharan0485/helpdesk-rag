"""Split a Markdown runbook into chunks, one per `##` section, with overlap for long ones."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    """One piece of a runbook that gets embedded and stored."""

    source: str  # file name, e.g. "vpn-troubleshooting.md"; this is what we cite
    heading: str  # the `##` heading text
    chunk_index: int  # position within the source file, starting at 0
    text: str  # "<title> - <heading>" followed by the section body


def _split_sections(markdown: str) -> tuple[str, list[tuple[str, str]]]:
    """Return (document title, [(heading, body), ...]).

    Anything before the first `##` heading (the `#` title and the disclaimer note)
    is not a section; we keep only the title.
    """
    title = ""
    sections: list[tuple[str, list[str]]] = []
    for line in markdown.splitlines():
        if line.startswith("## "):
            sections.append((line[3:].strip(), []))
        elif line.startswith("# ") and not title:
            title = line[2:].strip()
        elif sections:
            sections[-1][1].append(line)
    return title, [(heading, "\n".join(body).strip()) for heading, body in sections]


def _window(text: str, max_chars: int, overlap: int) -> list[str]:
    """Cut long text into pieces of at most max_chars, each repeating the last `overlap`
    characters of the previous piece. Prefers to cut at a line break."""
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    start = 0
    while True:
        end = min(start + max_chars, len(text))
        if end < len(text):
            # Look for a line break, but only far enough along that we always make progress.
            newline = text.rfind("\n", start + overlap + 1, end)
            if newline != -1:
                end = newline
        pieces.append(text[start:end].strip())
        if end >= len(text):
            return pieces
        start = end - overlap


def chunk_markdown(
    markdown: str, source: str, max_chars: int = 1200, overlap: int = 200
) -> list[Chunk]:
    """Turn one runbook into chunks. Empty sections are skipped."""
    if overlap >= max_chars:
        raise ValueError("overlap must be smaller than max_chars")
    title, sections = _split_sections(markdown)
    prefix_title = title or re.sub(r"\.md$", "", source)
    chunks: list[Chunk] = []
    for heading, body in sections:
        if not body:
            continue
        for piece in _window(body, max_chars, overlap):
            text = f"{prefix_title} - {heading}\n\n{piece}"
            chunks.append(Chunk(source, heading, len(chunks), text))
    return chunks
