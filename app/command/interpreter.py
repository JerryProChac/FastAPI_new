from __future__ import annotations

import re
import uuid

from sqlalchemy import select

from app.agents import AGENT_REGISTRY, get_agent
from app.command.schemas import CommandResponse
from app.models import Company, Contact, Deal
from app.services.crm import CRMService

_UUID_PATTERN = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"

_WORKLIST_RE = re.compile(
    r"\b(worklist|what'?s on my plate|what should i (work on|do)|today'?s (tasks|worklist))\b"
)
_APPROVE_RE = re.compile(rf"\bapprove\b.*?(?P<task_id>{_UUID_PATTERN})")
_LOOKUP_RE = re.compile(r"\b(show|status of|how'?s|how is)\b\s+(?P<name>.+?)(?:\s+(doing|going))?[?.!]*$")

HELP_TEXT = (
    "I didn't catch a command I know. Try: \"what's on my plate\", "
    "\"run the sales plan\", \"approve task <id>\", or \"how's Acme Corp doing\"."
)


def interpret_command(text: str, crm: CRMService) -> CommandResponse:
    """Rule-based text/voice command router.

    This is intentionally a small, deterministic grammar rather than an
    LLM-backed parser — no model/API is wired into this backend yet.
    It exists so the CRM and agents are reachable by a single text
    command surface today, and so a smarter (LLM-based) parser can be
    swapped in later behind the same `interpret_command` signature
    without callers changing.
    """
    normalized = text.strip().lower()

    if _WORKLIST_RE.search(normalized):
        return _handle_worklist(crm)

    approve_match = _APPROVE_RE.search(normalized)
    if approve_match:
        return _handle_approve(approve_match.group("task_id"), crm)

    if "plan" in normalized or "follow up" in normalized:
        return _handle_plan(normalized, crm)

    lookup_match = _LOOKUP_RE.search(normalized)
    if lookup_match:
        return _handle_lookup(lookup_match.group("name"), crm)

    return CommandResponse(intent="unknown", ok=False, reply=HELP_TEXT, data=None)


def _handle_worklist(crm: CRMService) -> CommandResponse:
    tasks = crm.worklist(limit=5)
    if not tasks:
        return CommandResponse(intent="query", ok=True, reply="Nothing pending — worklist is empty.", data=[])

    lines = [f"{i}. {t.title} (priority {t.priority_score})" for i, t in enumerate(tasks, start=1)]
    reply = "Here's what's next: " + " ".join(lines)
    return CommandResponse(intent="query", ok=True, reply=reply, data=[str(t.id) for t in tasks])


def _handle_plan(normalized: str, crm: CRMService) -> CommandResponse:
    mentioned = [name for name in AGENT_REGISTRY if name in normalized]
    if not mentioned and len(AGENT_REGISTRY) == 1:
        mentioned = list(AGENT_REGISTRY)
    if not mentioned:
        known = ", ".join(sorted(AGENT_REGISTRY)) or "none registered yet"
        return CommandResponse(
            intent="plan", ok=False, reply=f"Which agent should I run? I know: {known}.", data=None
        )

    agent_name = mentioned[0]
    agent = get_agent(agent_name, crm)
    tasks = agent.plan()

    if not tasks:
        reply = f"Ran the {agent_name} plan — nothing new, you're caught up."
    else:
        titles = "; ".join(t.title for t in tasks[:5])
        more = f", and {len(tasks) - 5} more" if len(tasks) > 5 else ""
        reply = f"Ran the {agent_name} plan — {len(tasks)} new task(s): {titles}{more}."

    return CommandResponse(intent="plan", ok=True, reply=reply, data=[str(t.id) for t in tasks])


def _handle_approve(task_id_str: str, crm: CRMService) -> CommandResponse:
    task = crm.tasks.get(uuid.UUID(task_id_str))
    if task is None:
        return CommandResponse(intent="command", ok=False, reply=f"I couldn't find task {task_id_str}.")
    if task.assigned_agent is None:
        return CommandResponse(
            intent="command", ok=False, reply="That task isn't assigned to an agent I can act on."
        )

    try:
        agent = get_agent(task.assigned_agent, crm)
        interaction = agent.approve(task)
    except KeyError:
        return CommandResponse(
            intent="command", ok=False, reply=f"No agent named '{task.assigned_agent}' is registered."
        )
    except ValueError as exc:
        return CommandResponse(intent="command", ok=False, reply=str(exc))

    return CommandResponse(
        intent="command",
        ok=True,
        reply=f'Done — sent: "{interaction.summary}"',
        data={"interaction_id": str(interaction.id)},
    )


def _handle_lookup(name: str, crm: CRMService) -> CommandResponse:
    name = name.strip()
    like = f"%{name}%"

    companies = list(crm.db.scalars(select(Company).where(Company.name.ilike(like))))
    contacts = list(
        crm.db.scalars(select(Contact).where((Contact.first_name.ilike(like)) | (Contact.last_name.ilike(like))))
    )
    deals = list(crm.db.scalars(select(Deal).where(Deal.title.ilike(like))))

    if not (companies or contacts or deals):
        return CommandResponse(intent="query", ok=True, reply=f'Nothing found matching "{name}".', data=[])

    parts = []
    if companies:
        parts.append("companies: " + ", ".join(c.name for c in companies))
    if contacts:
        parts.append("contacts: " + ", ".join(f"{c.first_name} {c.last_name}".strip() for c in contacts))
    if deals:
        parts.append("deals: " + ", ".join(f"{d.title} ({d.stage.value}, ${d.value:g})" for d in deals))

    return CommandResponse(
        intent="query",
        ok=True,
        reply="Found " + "; ".join(parts) + ".",
        data={
            "companies": [str(c.id) for c in companies],
            "contacts": [str(c.id) for c in contacts],
            "deals": [str(d.id) for d in deals],
        },
    )
