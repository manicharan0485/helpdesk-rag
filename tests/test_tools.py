import json
from pathlib import Path

import pytest

from app.llm import ToolCall
from app.tools import ToolCallLog, ToolContext, get_device_compliance

DEVICES = Path("data/devices.json")


def test_real_mock_data_has_every_scenario() -> None:
    data = json.loads(DEVICES.read_text(encoding="utf-8"))
    emails = {u["email"] for u in data["users"]}
    assert len(emails) >= 5
    flat = [d for u in data["users"] for d in u["devices"]]
    assert any(d["compliant"] for d in flat)
    assert any(not d["compliant"] and d["issues"] for d in flat)
    assert any(not u["devices"] for u in data["users"])  # a user with no enrolled device


def test_non_compliant_user_returns_issues() -> None:
    result = get_device_compliance("alice.smith@contoso.example", DEVICES)
    assert result["found"] is True
    device = result["devices"][0]
    assert device["compliant"] is False
    assert "BitLocker" in device["issues"][0]


def test_lookup_is_case_and_space_insensitive() -> None:
    result = get_device_compliance("  BOB.Jones@Contoso.example ", DEVICES)
    assert result["found"] is True
    assert result["devices"][0]["compliant"] is True


def test_unknown_user_is_not_found() -> None:
    assert get_device_compliance("nobody@contoso.example", DEVICES) == {"found": False}


def test_user_with_no_enrolled_device() -> None:
    assert get_device_compliance("dave.wilson@contoso.example", DEVICES) == {
        "found": True,
        "devices": [],
    }


@pytest.mark.parametrize("bad", ["", "not-an-email", "a@b", "two words@x.com"])
def test_malformed_email_is_an_error_not_a_crash(bad: str) -> None:
    assert get_device_compliance(bad, DEVICES) == {"error": "invalid_email"}


def make_context(tmp_path: Path) -> tuple[ToolContext, Path]:
    log_path = tmp_path / "logs" / "tool_calls.jsonl"
    return ToolContext(DEVICES, ToolCallLog(log_path)), log_path


def test_execute_allows_own_lookup_and_logs_it(tmp_path: Path) -> None:
    context, log_path = make_context(tmp_path)
    call = ToolCall("1", "get_device_compliance", {"user_email": "alice.smith@contoso.example"})
    result, record = context.execute(call, "alice.smith@contoso.example")
    assert result["found"] is True
    assert record.allowed is True
    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    logged = json.loads(lines[0])
    assert logged["tool"] == "get_device_compliance"
    assert logged["authenticated_user"] == "alice.smith@contoso.example"
    assert logged["allowed"] is True
    assert logged["arguments"] == {"user_email": "alice.smith@contoso.example"}
    assert logged["timestamp"] and logged["duration_ms"] >= 0


def test_execute_refuses_lookup_of_another_person_and_still_logs(tmp_path: Path) -> None:
    context, log_path = make_context(tmp_path)
    call = ToolCall("1", "get_device_compliance", {"user_email": "bob.jones@contoso.example"})
    result, record = context.execute(call, "alice.smith@contoso.example")
    assert "not_authorised" in result["error"]
    assert "devices" not in result  # no data leaked
    assert record.allowed is False
    logged = json.loads(log_path.read_text(encoding="utf-8").splitlines()[0])
    assert logged["allowed"] is False
    assert logged["authenticated_user"] == "alice.smith@contoso.example"


def test_execute_unknown_tool_is_refused_and_logged(tmp_path: Path) -> None:
    context, log_path = make_context(tmp_path)
    result, record = context.execute(ToolCall("1", "delete_everything", {}), "a@b.example")
    assert result == {"error": "unknown_tool"}
    assert record.allowed is False
    assert len(log_path.read_text(encoding="utf-8").splitlines()) == 1


def test_missing_argument_is_refused_not_a_crash(tmp_path: Path) -> None:
    context, _ = make_context(tmp_path)
    _, record = context.execute(ToolCall("1", "get_device_compliance", {}), "a@b.example")
    assert record.allowed is False


def test_log_appends_one_line_per_call(tmp_path: Path) -> None:
    context, log_path = make_context(tmp_path)
    call = ToolCall("1", "get_device_compliance", {"user_email": "bob.jones@contoso.example"})
    for _ in range(3):
        context.execute(call, "bob.jones@contoso.example")
    assert len(log_path.read_text(encoding="utf-8").splitlines()) == 3
