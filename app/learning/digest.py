from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy import select

from app.learning.evaluator import success_rate
from app.models import Task
from app.models.enums import TaskOutcome
from app.services.crm import CRMService

_SUCCESS_OUTCOMES = {TaskOutcome.WON, TaskOutcome.REPLIED, TaskOutcome.COMPLETED}
_DEFAULT_WINDOW = timedelta(days=7)


def weekly_digest(crm: CRMService, *, since: datetime | None = None) -> str:
    """Plain-language summary of what happened and what the learning
    loop currently thinks of each playbook — the "here's what changed
    and why" digest a human can read without opening the API."""
    since = since or (datetime.utcnow() - _DEFAULT_WINDOW)

    stmt = select(Task).where(Task.completed_at.is_not(None), Task.completed_at >= since)
    completed = list(crm.db.scalars(stmt))

    if not completed:
        activity = "No tasks were completed in the last 7 days."
    else:
        by_agent: dict[str, list[Task]] = defaultdict(list)
        for task in completed:
            by_agent[task.assigned_agent or "unassigned"].append(task)

        parts = []
        for agent, agent_tasks in sorted(by_agent.items()):
            successes = sum(1 for t in agent_tasks if t.outcome in _SUCCESS_OUTCOMES)
            parts.append(f"{agent}: {len(agent_tasks)} task(s) completed, {successes} successful")
        activity = "Activity — " + "; ".join(parts) + "."

    playbook_lines = []
    for playbook in crm.playbooks.list(limit=1000):
        active = next((v for v in playbook.versions if v.is_active), None)
        if active is None:
            continue

        rate = success_rate(active)
        rate_text = f"{rate:.0%}" if rate is not None else "no outcomes yet"
        line = f'"{playbook.name}" v{active.version}: {rate_text}'

        challenger = next((v for v in playbook.versions if v.is_challenger), None)
        if challenger is not None:
            challenger_rate = success_rate(challenger)
            challenger_text = f"{challenger_rate:.0%}" if challenger_rate is not None else "gathering data"
            line += f" (testing v{challenger.version}: {challenger_text})"

        playbook_lines.append(line)

    if not playbook_lines:
        return activity

    return activity + " Playbooks — " + "; ".join(playbook_lines) + "."
