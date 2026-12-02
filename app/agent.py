"""A small agent loop: let the model call tools, run them safely, then get the final answer."""

from __future__ import annotations

import json

from app.llm import ChatClient, LLMError, Message
from app.prompts import REFUSED_OTHER_USER_ANSWER
from app.tools import TOOLS, ToolCallRecord, ToolContext

MAX_STEPS = 3  # at most 2 rounds of tool calls, then a final answer


def run_agent(
    chat: ChatClient,
    system: str,
    user_prompt: str,
    tools: ToolContext,
    authenticated_email: str,
    max_steps: int = MAX_STEPS,
) -> tuple[str, list[ToolCallRecord]]:
    """Ask the model; if it calls a tool, run it (with authorization) and ask again.

    Returns the final answer text and the audit records of every tool call made.
    On the last allowed step no tools are offered, which forces a text answer, so a
    model that keeps calling tools cannot loop forever.
    """
    messages: list[Message] = [{"role": "user", "content": user_prompt}]
    records: list[ToolCallRecord] = []
    for step in range(max_steps):
        is_last = step == max_steps - 1
        turn = chat.chat(system, messages, None if is_last else TOOLS)
        if not turn.tool_calls:
            return turn.text, records
        messages.append(
            {
                "role": "assistant",
                "content": turn.text,
                "tool_calls": turn.tool_calls,
                "raw": turn.raw,
            }
        )
        refused = False
        for call in turn.tool_calls:
            result, record = tools.execute(call, authenticated_email)
            records.append(record)
            refused = refused or not record.allowed
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "name": call.name,
                    "content": json.dumps(result),
                }
            )
        if refused:
            # Don't let the model improvise around a refusal (ADR-014): fixed answer, no more calls.
            return REFUSED_OTHER_USER_ANSWER, records
    raise LLMError("The model kept calling tools without answering")
