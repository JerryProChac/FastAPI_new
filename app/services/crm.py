from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.events.bus import dispatch
from app.models import (
    AuditLog,
    Company,
    Contact,
    Deal,
    Event,
    Interaction,
    Playbook,
    PlaybookVersion,
    Task,
)
from app.models.enums import TaskOutcome, TaskStatus
from app.services.base import Repository

_SUCCESS_OUTCOMES = {TaskOutcome.WON, TaskOutcome.REPLIED, TaskOutcome.COMPLETED}


class CRMService:
    """Single API surface every agent and the command interface talk to.

    Wraps the CRM tables with domain-shaped methods (create_task,
    log_interaction, record_decision, ...) so callers never touch raw SQL.
    """

    def __init__(self, db: Session) -> None:
        self.db = db
        self.contacts = Repository(db, Contact)
        self.companies = Repository(db, Company)
        self.deals = Repository(db, Deal)
        self.tasks = Repository(db, Task)
        self.interactions = Repository(db, Interaction)
        self.events = Repository(db, Event)
        self.playbooks = Repository(db, Playbook)
        self.playbook_versions = Repository(db, PlaybookVersion)
        self.audit_logs = Repository(db, AuditLog)

    def get_playbook_by_name(self, name: str) -> Playbook | None:
        return self.db.scalars(select(Playbook).where(Playbook.name == name)).first()

    def create_task(self, **kwargs: Any) -> Task:
        task = self.tasks.create(**kwargs)
        self.log_event("task.created", {"task_id": str(task.id)})
        return task

    def log_interaction(self, **kwargs: Any) -> Interaction:
        interaction = self.interactions.create(**kwargs)
        self.log_event(
            "interaction.logged",
            {
                "interaction_id": str(interaction.id),
                "contact_id": str(interaction.contact_id) if interaction.contact_id else None,
                "deal_id": str(interaction.deal_id) if interaction.deal_id else None,
                "channel": interaction.channel.value,
                "direction": interaction.direction.value,
            },
        )
        return interaction

    def log_event(self, type: str, payload: dict | None = None) -> Event:
        """Persist an event and synchronously dispatch it to any handlers
        registered via `app.events.bus.on` — this is what lets agents
        react immediately to something happening instead of only
        finding out on their next plan() poll."""
        event = self.events.create(type=type, payload=payload or {})
        dispatch(type, payload or {}, self)
        return event

    def record_decision(
        self,
        *,
        agent: str,
        action: str,
        autonomy_level: str,
        input_snapshot: dict,
        outcome: str | None = None,
    ) -> AuditLog:
        return self.audit_logs.create(
            agent=agent,
            action=action,
            autonomy_level=autonomy_level,
            input_snapshot=input_snapshot,
            outcome=outcome,
        )

    def complete_task(self, task: Task, *, outcome: TaskOutcome) -> Task:
        task.status = TaskStatus.DONE
        task.outcome = outcome
        task.completed_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(task)

        if task.playbook_version_id:
            version = self.playbook_versions.get(task.playbook_version_id)
            if version is not None:
                if outcome in _SUCCESS_OUTCOMES:
                    version.success_count += 1
                else:
                    version.failure_count += 1
                self.db.commit()

        self.log_event("task.completed", {"task_id": str(task.id), "outcome": outcome.value})
        return task

    def cancel_task(self, task: Task, *, reason: str) -> Task:
        """Cancel a task that's moot — e.g. its deal already closed —
        rather than leaving it to sit stale in a worklist until a human
        notices. Deliberately doesn't touch playbook success/failure
        counts: a cancellation says nothing about whether the playbook
        would have worked, so it shouldn't skew the learning loop."""
        task.status = TaskStatus.CANCELLED
        task.completed_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(task)

        self.log_event("task.cancelled", {"task_id": str(task.id), "reason": reason})
        return task

    def worklist(self, *, limit: int = 20) -> list[Task]:
        """The ranked "who to work next, and why" queue: pending tasks by
        priority score, tie-broken by the nearest due date."""
        stmt = (
            select(Task)
            .where(Task.status == TaskStatus.PENDING)
            .order_by(Task.priority_score.desc(), Task.due_at.asc().nulls_last())
            .limit(limit)
        )
        return list(self.db.scalars(stmt))
