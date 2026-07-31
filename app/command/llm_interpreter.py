from __future__ import annotations

import logging

import anthropic

from app.command import actions
from app.command.actions import HELP_TEXT
from app.command.schemas import CommandResponse
from app.core.config import settings
from app.services.crm import CRMService

logger = logging.getLogger(__name__)

_ROUTE_COMMAND_TOOL = {
    "name": "route_command",
    "description": (
        "Classify a business-operations voice/text command and extract its "
        "parameters. Always call this tool exactly once."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "intent": {
                "type": "string",
                "enum": ["worklist", "plan", "approve", "lookup", "unknown"],
                "description": (
                    "worklist: what to work on next. plan: run an agent's planning "
                    "pass over the CRM. approve: approve and send a specific task by "
                    "id. lookup: find a contact, company, or deal by name. unknown: "
                    "none of the above."
                ),
            },
            "agent_name": {
                "type": "string",
                "description": "The agent to run, e.g. 'sales' or 'hr'. Only set for intent=plan.",
            },
            "task_id": {
                "type": "string",
                "description": "The UUID of the task to approve. Only set for intent=approve.",
            },
            "query": {
                "type": "string",
                "description": "The name to search for. Only set for intent=lookup.",
            },
        },
        "required": ["intent"],
    },
}

_SYSTEM_PROMPT = (
    "You route short voice/text commands for a business-operations CRM to "
    "one of a fixed set of actions. Extract only what's explicitly said — "
    "don't invent an agent name, task id, or search query that isn't in the "
    "text."
)


def interpret_command_llm(text: str, crm: CRMService) -> CommandResponse | None:
    """LLM-backed command parser: one forced tool call classifies intent,
    then dispatches to the same `app.command.actions` functions the
    rule-based grammar uses — the LLM only chooses *which* action and its
    arguments, never executes anything itself.

    Returns None (never raises) on any API failure, a safety refusal, or an
    unparseable tool call, so callers fall back to the deterministic
    rule-based grammar instead of the command endpoint failing outright.
    """
    try:
        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        response = client.messages.create(
            model=settings.COMMAND_LLM_MODEL,
            max_tokens=256,
            output_config={"effort": "low"},
            system=_SYSTEM_PROMPT,
            tools=[_ROUTE_COMMAND_TOOL],
            tool_choice={"type": "tool", "name": "route_command"},
            messages=[{"role": "user", "content": text}],
        )
    except Exception as exc:  # any failure here must degrade gracefully, never 500 /command
        logger.warning("command LLM call failed, falling back to rule-based grammar: %s", exc)
        return None

    if response.stop_reason == "refusal":
        logger.warning("command LLM refused the request, falling back to rule-based grammar")
        return None

    tool_use = next((block for block in response.content if block.type == "tool_use"), None)
    if tool_use is None:
        return None

    route = tool_use.input
    intent = route.get("intent", "unknown")

    if intent == "worklist":
        return actions.worklist_query(crm)
    if intent == "plan":
        return actions.run_plan(route.get("agent_name"), crm)
    if intent == "approve":
        task_id = route.get("task_id")
        if not task_id:
            return None
        return actions.approve_task_by_id(task_id, crm)
    if intent == "lookup":
        query = route.get("query")
        if not query:
            return None
        return actions.lookup_by_name(query, crm)

    return CommandResponse(intent="unknown", ok=False, reply=HELP_TEXT, data=None)
