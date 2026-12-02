"""Check the Claude API integration with YOUR key from .env.

Run with:  python -m app.check_claude

This makes 3 small real API calls (a few cents at most): a plain answer, a tool-call request,
and a full tool round-trip. It exists because the Claude path is otherwise only tested with
fake clients. The key is read from .env / the environment and is never printed.
"""

import sys
from pathlib import Path

from app.agent import run_agent
from app.config import Settings, get_settings
from app.llm import AnthropicChat, ChatClient, LLMError
from app.tools import TOOLS, ToolCallLog, ToolContext

EMAIL = "alice.smith@contoso.example"
ASK = f"My work email is {EMAIL}. Please check the compliance status of my devices."


def run_checks(chat: ChatClient, devices_path: Path) -> list[tuple[str, bool, str]]:
    """Return (check name, passed, detail) for each check. Does not raise on model errors."""
    results: list[tuple[str, bool, str]] = []

    def record(name: str, check) -> None:
        try:
            passed, detail = check()
        except Exception as exc:  # report any failure as a result, never crash the report
            passed, detail = False, f"{type(exc).__name__}: {exc}"
        results.append((name, passed, detail))

    def plain() -> tuple[bool, str]:
        text = chat.complete("Answer in one short sentence.", "What is 2 + 2?")
        return bool(text.strip()), text.strip()[:80]

    def tool_request() -> tuple[bool, str]:
        turn = chat.chat(
            "Use the tool when asked about devices.", [{"role": "user", "content": ASK}], TOOLS
        )
        names = [c.name for c in turn.tool_calls]
        return names == ["get_device_compliance"], f"tool calls requested: {names}"

    def round_trip() -> tuple[bool, str]:
        ctx = ToolContext(devices_path, ToolCallLog(None))
        answer, records = run_agent(chat, "Use the tool when asked about devices.", ASK, ctx, EMAIL)
        ok = bool(records) and records[0].allowed and bool(answer.strip())
        return ok, f"{len(records)} tool call(s); answer starts: {answer.strip()[:60]!r}"

    record("plain answer", plain)
    record("model requests the tool", tool_request)
    record("full tool round-trip (tool result sent back)", round_trip)
    return results


def main(settings: Settings | None = None) -> int:
    settings = settings or get_settings()
    try:
        chat = AnthropicChat(settings.anthropic_api_key, settings.anthropic_model)
    except LLMError as exc:
        print(f"Cannot start: {exc}")
        print("Put ANTHROPIC_API_KEY=... in your .env file (never in chat or git), then re-run.")
        return 2
    print(f"Checking Claude model {settings.anthropic_model!r} ...")
    results = run_checks(chat, Path(settings.devices_path))
    for name, passed, detail in results:
        print(f"{'PASS' if passed else 'FAIL'}  {name}: {detail}")
    failed = [r for r in results if not r[1]]
    print("All checks passed." if not failed else f"{len(failed)} check(s) failed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
