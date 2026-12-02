"""The device-compliance tool, its authorization check, and the tool-call audit log."""

from __future__ import annotations

import datetime
import json
import logging
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from app.llm import ToolCall, ToolSpec

logger = logging.getLogger("helpdesk.tools")

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

GET_DEVICE_COMPLIANCE = ToolSpec(
    name="get_device_compliance",
    description=(
        "Look up the Intune compliance status of the employee's own devices: whether each device "
        "is compliant and which compliance issues it has. Use it only when the employee asks "
        "about THEIR OWN device being blocked, non-compliant or unable to reach email, Teams or "
        "SharePoint. Do not use it for general how-to questions."
    ),
    parameters={
        "type": "object",
        "properties": {
            "user_email": {
                "type": "string",
                "description": "The employee's work email, exactly as given in the message.",
            }
        },
        "required": ["user_email"],
    },
)

TOOLS = [GET_DEVICE_COMPLIANCE]

# The tool is only offered to the model when retrieval found one of these runbooks (ADR-011).
# A small local model called the tool on every question when it was always offered.
TOOL_SOURCES = frozenset({"intune-device-compliance.md"})


def get_device_compliance(user_email: str, devices_path: Path) -> dict[str, Any]:
    """Return mock Intune compliance data for one user, read from a JSON file.

    Result shapes: {"found": True, "devices": [...]} (an empty list means no enrolled device)
    or {"found": False}, or {"error": "..."} for a malformed email.
    """
    email = user_email.strip().lower()
    if not EMAIL_PATTERN.match(email):
        return {"error": "invalid_email"}
    data = json.loads(devices_path.read_text(encoding="utf-8"))
    for user in data["users"]:
        if user["email"].lower() == email:
            return {"found": True, "devices": user["devices"]}
    return {"found": False}


@dataclass(frozen=True)
class ToolCallRecord:
    """One audit-log entry. Written for EVERY tool call the model makes, allowed or not."""

    timestamp: str
    authenticated_user: str  # who is asking (not what the model claimed)
    tool: str
    arguments: dict[str, Any]
    allowed: bool
    result: dict[str, Any]
    duration_ms: float


class ToolCallLog:
    """Writes each record to the application log and, if a path is set, to a JSON-lines file."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path

    def write(self, record: ToolCallRecord) -> None:
        line = json.dumps(asdict(record), ensure_ascii=False)
        logger.info("tool_call %s", line)
        if self._path is not None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")


@dataclass
class ToolContext:
    """Everything needed to run tools safely for one request."""

    devices_path: Path
    log: ToolCallLog

    def execute(
        self, call: ToolCall, authenticated_email: str
    ) -> tuple[dict[str, Any], ToolCallRecord]:
        """Run one tool call requested by the model, enforce authorization, and log it.

        Security rule: the model may only look up the person who is actually asking. If the
        email in the call differs from the authenticated email, the call is refused. This stops
        a user (or text injected into a prompt) from reading someone else's device data.
        """
        start = time.perf_counter()
        allowed = False
        if call.name != GET_DEVICE_COMPLIANCE.name:
            result: dict[str, Any] = {"error": "unknown_tool"}
        else:
            requested = str(call.arguments.get("user_email", "")).strip().lower()
            if requested != authenticated_email.strip().lower():
                result = {"error": "not_authorised: you can only look up your own devices"}
            else:
                allowed = True
                result = get_device_compliance(requested, self.devices_path)
        record = ToolCallRecord(
            timestamp=datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
            authenticated_user=authenticated_email,
            tool=call.name,
            arguments=call.arguments,
            allowed=allowed,
            result=result,
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
        )
        self.log.write(record)
        return result, record
