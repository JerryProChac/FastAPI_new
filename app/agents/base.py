from __future__ import annotations

import random
from abc import ABC, abstractmethod
from typing import ClassVar

from app.models import Interaction, PlaybookVersion, Task
from app.models.enums import AutonomyLevel, TaskStatus
from app.services.crm import CRMService

CHALLENGER_TRAFFIC_SHARE = 0.2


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

    def get_playbook_version_for_task(self, playbook_name: str, default_prompt: str) -> PlaybookVersion:
        """Pick which playbook version a new task should run, seeding a
        v1 from `default_prompt` the first time it's asked for.

        If the learning loop currently has a challenger version under
        test for this playbook, a fixed share of new tasks are routed
        to it instead of the active version — that's what lets it earn
        its own outcome stats without ever fully replacing the
        incumbent until `run_learning_cycle` decides it's proven
        better (see app/learning/evaluator.py).
        """
        playbook = self.crm.get_playbook_by_name(playbook_name)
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

        challenger = next((v for v in playbook.versions if v.is_challenger), None)
        if challenger is not None and random.random() < CHALLENGER_TRAFFIC_SHARE:
            return challenger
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
