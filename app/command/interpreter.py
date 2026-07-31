from __future__ import annotations

import re

from app.command import actions
from app.command.actions import HELP_TEXT
from app.command.schemas import CommandResponse
from app.core.config import settings
from app.services.crm import CRMService

_UUID_PATTERN = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"

_WORKLIST_RE = re.compile(
    r"\b(worklist|what'?s on my plate|what should i (work on|do)|today'?s (tasks|worklist))\b"
)
_APPROVE_RE = re.compile(rf"\bapprove\b.*?(?P<task_id>{_UUID_PATTERN})")
_LOOKUP_RE = re.compile(r"\b(show|status of|how'?s|how is)\b\s+(?P<name>.+?)(?:\s+(doing|going))?[?.!]*$")


def interpret_command_rule_based(text: str, crm: CRMService) -> CommandResponse:
    """Deterministic text/voice command grammar — always available, no API
    key required. Recognizes a fixed set of phrasings and dispatches to
    `app.command.actions`, the same execution layer the LLM-backed parser
    (`app.command.llm_interpreter`) uses, so swapping the parser never
    changes what a command actually does.
    """
    normalized = text.strip().lower()

    if _WORKLIST_RE.search(normalized):
        return actions.worklist_query(crm)

    approve_match = _APPROVE_RE.search(normalized)
    if approve_match:
        return actions.approve_task_by_id(approve_match.group("task_id"), crm)

    if "plan" in normalized or "follow up" in normalized:
        from app.agents import AGENT_REGISTRY

        mentioned = next((name for name in AGENT_REGISTRY if name in normalized), None)
        return actions.run_plan(mentioned, crm)

    lookup_match = _LOOKUP_RE.search(normalized)
    if lookup_match:
        return actions.lookup_by_name(lookup_match.group("name"), crm)

    return CommandResponse(intent="unknown", ok=False, reply=HELP_TEXT, data=None)


def interpret_command(text: str, crm: CRMService) -> CommandResponse:
    """Single entry point for the `/command` endpoint. Uses the LLM-backed
    parser (app/command/llm_interpreter.py) when `ANTHROPIC_API_KEY` is
    configured, falling back to the deterministic grammar above when it
    isn't — or if the LLM call fails or is refused for any reason.
    """
    if settings.ANTHROPIC_API_KEY:
        from app.command.llm_interpreter import interpret_command_llm

        result = interpret_command_llm(text, crm)
        if result is not None:
            return result

    return interpret_command_rule_based(text, crm)
