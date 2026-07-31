from __future__ import annotations

import uuid

from sqlalchemy import select

from app.agents import AGENT_REGISTRY, get_agent
from app.command.schemas import CommandResponse
from app.models import Company, Contact, Deal
from app.services.crm import CRMService

HELP_TEXT = (
    "I didn't catch a command I know. Try: \"what's on my plate\", "
    "\"run the sales plan\", \"approve task <id>\", or \"how's Acme Corp doing\"."
)


def worklist_query(crm: CRMService) -> CommandResponse:
    tasks = crm.worklist(limit=5)
    if not tasks:
        return CommandResponse(intent="query", ok=True, reply="Nothing pending — worklist is empty.", data=[])

    lines = [f"{i}. {t.title} (priority {t.priority_score})" for i, t in enumerate(tasks, start=1)]
    reply = "Here's what's next: " + " ".join(lines)
    return CommandResponse(intent="query", ok=True, reply=reply, data=[str(t.id) for t in tasks])


def run_plan(agent_name: str | None, crm: CRMService) -> CommandResponse:
    resolved = agent_name if agent_name in AGENT_REGISTRY else None
    if resolved is None and len(AGENT_REGISTRY) == 1:
        resolved = next(iter(AGENT_REGISTRY))
    if resolved is None:
        known = ", ".join(sorted(AGENT_REGISTRY)) or "none registered yet"
        return CommandResponse(
            intent="plan", ok=False, reply=f"Which agent should I run? I know: {known}.", data=None
        )

    agent = get_agent(resolved, crm)
    tasks = agent.plan()

    if not tasks:
        reply = f"Ran the {resolved} plan — nothing new, you're caught up."
    else:
        titles = "; ".join(t.title for t in tasks[:5])
        more = f", and {len(tasks) - 5} more" if len(tasks) > 5 else ""
        reply = f"Ran the {resolved} plan — {len(tasks)} new task(s): {titles}{more}."

    return CommandResponse(intent="plan", ok=True, reply=reply, data=[str(t.id) for t in tasks])


def approve_task_by_id(task_id_str: str, crm: CRMService) -> CommandResponse:
    try:
        task_id = uuid.UUID(task_id_str)
    except ValueError:
        return CommandResponse(
            intent="command", ok=False, reply=f"'{task_id_str}' doesn't look like a valid task id."
        )

    task = crm.tasks.get(task_id)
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


def lookup_by_name(name: str, crm: CRMService) -> CommandResponse:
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
