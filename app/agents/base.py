from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

from sqlalchemy import select

from app.models import Interaction, Playbook, PlaybookVersion, Task
from app.models.enums import AutonomyLevel, TaskStatus
from app.services.crm import CRMService


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return f"{{{key}}}"


def render_prompt(template: str, **context: str) -> str:
    """Fill a playbook prompt's {placeholders}; unknown ones pass through
    unchanged instead of raising, since prompt authors and CRM fields
    evolve independently."""
    return template.format_map(_SafeDict(**context))


class Agent(ABC):
    """Base class every specialist agent (sales, marketing, HR, ...)
    implements. All shared infra — playbook bootstrap/versioning,
    autonomy enforcement — lives here so a new agent is a `plan()` +
    `execute()` implementation, not a rewrite of the plumbing.
    """

    name: ClassVar[str]
    default_autonomy: AutonomyLevel = AutonomyLevel.APPROVE_TO_SEND

    def __init__(self, crm: CRMService) -> None:
        self.crm = crm

    @abstractmethod
    def plan(self) -> list[Task]:
        """Look at current CRM state and create/refresh this agent's
        Tasks. Returns the tasks it created this run."""

    @abstractmethod
    def execute(self, task: Task) -> Interaction:
        """Actually perform a task's action (send the message, place the
        call, ...) and log the resulting Interaction."""

    def get_active_playbook_version(self, playbook_name: str, default_prompt: str) -> PlaybookVersion:
        """Fetch this agent's active playbook version, seeding a v1 from
        `default_prompt` the first time it's asked for."""
        playbook = self.crm.db.scalars(select(Playbook).where(Playbook.name == playbook_name)).first()
        if playbook is None:
            playbook = self.crm.playbooks.create(name=playbook_name, agent=self.name)

        active = next((v for v in playbook.versions if v.is_active), None)
        if active is None:
            active = self.crm.playbook_versions.create(
                playbook_id=playbook.id,
                version=len(playbook.versions) + 1,
                prompt=default_prompt,
                is_active=True,
            )
        return active

    def approve(self, task: Task) -> Interaction:
        """Human-in-the-loop approval for a suggested/approve-to-send
        task: execute it now. Raises ValueError on a task that isn't
        this agent's, or isn't waiting on approval."""
        if task.assigned_agent != self.name:
            raise ValueError(f"task {task.id} is not assigned to agent '{self.name}'")
        if task.status != TaskStatus.PENDING:
            raise ValueError(f"task {task.id} is not pending (status={task.status.value})")
        return self.execute(task)
