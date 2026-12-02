"""Make the citations in an answer trustworthy.

The model is asked to cite runbook files in [square brackets], but small models sometimes cite
the wrong file or invent one (ADR-013). We never trust the model's citations: any bracketed
citation that is not one of the files we actually retrieved is removed, and if none is left the
best retrieved file is appended. The structured `sources` list was always correct; this makes
the text match it.
"""

import re

_BRACKETS = re.compile(r"\[([^\[\]\n]+)\]")


def sanitize_citations(answer: str, retrieved_files: list[str]) -> str:
    """Keep only citations of retrieved files; guarantee at least one is present.

    `retrieved_files` is ordered best-first. Any `[...]` group in the answer is treated as a
    citation attempt: parts naming a retrieved file are kept, everything else is dropped.
    """
    allowed = set(retrieved_files)

    def keep_valid(match: re.Match[str]) -> str:
        parts = [p.strip() for p in re.split(r"[;,]", match.group(1))]
        valid = [p for p in parts if p in allowed]
        return f"[{', '.join(valid)}]" if valid else ""

    cleaned = _BRACKETS.sub(keep_valid, answer)
    # Tidy the gaps left by removed citations (but keep line breaks).
    cleaned = re.sub(r"[ \t]+([.,;:!?])", r"\1", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned).strip()

    if retrieved_files and not any(f"[{f}" in cleaned or f", {f}" in cleaned for f in allowed):
        cleaned += f"\n\n[{retrieved_files[0]}]"
    return cleaned
