from app.citations import sanitize_citations

FILES = ["wifi-and-network.md", "outlook-email-issues.md"]


def test_valid_citation_is_kept() -> None:
    text = "Use Contoso-Guest. [wifi-and-network.md]"
    assert sanitize_citations(text, FILES) == text


def test_wrong_file_is_removed_and_the_best_source_is_added() -> None:
    result = sanitize_citations("Use Contoso-Guest. [vpn-troubleshooting.md]", FILES)
    assert "vpn-troubleshooting" not in result
    assert result.endswith("[wifi-and-network.md]")


def test_title_style_citation_is_removed() -> None:
    result = sanitize_citations("Open Outlook. [Outlook and Email Issues - Set OOO]", FILES)
    assert "Outlook and Email Issues" not in result
    assert "Open Outlook." in result


def test_mixed_valid_and_invalid_keeps_only_the_valid_part() -> None:
    result = sanitize_citations("Step. [wifi-and-network.md, made-up.md]", FILES)
    assert result == "Step. [wifi-and-network.md]"


def test_citation_of_a_file_that_was_not_retrieved_is_dropped_even_if_it_exists() -> None:
    # printer-setup.md is a real runbook but was not among this answer's sources.
    result = sanitize_citations("Do it. [printer-setup.md] Then [wifi-and-network.md]", FILES)
    assert "printer-setup" not in result
    assert "[wifi-and-network.md]" in result


def test_no_extra_source_is_added_when_a_valid_citation_remains() -> None:
    result = sanitize_citations("a [outlook-email-issues.md]", FILES)
    assert result == "a [outlook-email-issues.md]"


def test_line_breaks_in_steps_are_preserved() -> None:
    result = sanitize_citations("1. One [bad.md]\n2. Two [wifi-and-network.md]", FILES)
    assert result == "1. One\n2. Two [wifi-and-network.md]"
