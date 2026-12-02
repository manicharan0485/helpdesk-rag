from pathlib import Path

from app.check_claude import main, run_checks
from app.config import Settings
from app.llm import AssistantTurn, ToolCall

DEVICES = Path("data/devices.json")


class FakeClaude:
    """Plays the part of a model that behaves correctly: answers, then calls the tool once."""

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, system: str, user: str) -> str:
        return "4"

    def chat(self, system, messages, tools=None) -> AssistantTurn:
        self.calls += 1
        if tools and messages[-1]["role"] == "user":
            return AssistantTurn(
                "",
                [
                    ToolCall(
                        "1", "get_device_compliance", {"user_email": "alice.smith@contoso.example"}
                    )
                ],
            )
        return AssistantTurn("BitLocker is off on your laptop.")


class BrokenClaude(FakeClaude):
    def complete(self, system: str, user: str) -> str:
        raise RuntimeError("boom")


def test_all_checks_pass_with_a_well_behaved_model() -> None:
    results = run_checks(FakeClaude(), DEVICES)
    assert [r[1] for r in results] == [True, True, True]


def test_a_failing_call_is_reported_not_raised() -> None:
    results = run_checks(BrokenClaude(), DEVICES)
    assert results[0][1] is False and "boom" in results[0][2]


def test_main_without_a_key_exits_with_a_clear_message_and_no_network(capsys) -> None:
    settings = Settings(anthropic_api_key="", _env_file=None)
    assert main(settings) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().out
