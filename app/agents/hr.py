from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select

from app.agents.base import Agent, render_prompt
from app.agents.registry import register_agent
from app.events.bus import on
from app.models import Contact, Interaction, Task
from app.models.enums import AutonomyLevel, InteractionChannel, InteractionDirection, TaskOutcome, TaskStatus
from app.services.crm import CRMService

DEFAULT_PROMPT = "Hi {first_name}, {reason} Let me know if anything comes up."

REASON_BY_STAGE = {
    "onboarding": "let's make sure you're fully set up — sending over your onboarding checklist.",
    "review_due": "it's time to schedule your performance check-in.",
}

STAGE_BASE_PRIORITY = {
    "onboarding": 5.0,
    "review_due": 8.0,
}


@register_agent
class HRAgent(Agent):
    """People-ops follow-up: turns contacts sitting in an onboarding or
    review-due stage into a prioritized, playbook-driven outreach
    queue. No hiring/firing action lives here — those stay manual
    regardless of autonomy level, per the ecosystem's working
    agreement on money/legal-adjacent actions."""

    name = "hr"

    def score_contact(self, contact: Contact) -> float:
        base = STAGE_BASE_PRIORITY.get(contact.relationship_stage, 1.0)
        days_stale = (datetime.utcnow() - contact.updated_at).days
        return round(base + min(days_stale, 30) * 0.1, 2)

    def _has_open_task(self, contact: Contact) -> bool:
        stmt = select(Task).where(
            Task.contact_id == contact.id,
            Task.assigned_agent == self.name,
            Task.status.in_((TaskStatus.PENDING, TaskStatus.IN_PROGRESS)),
        )
        return self.crm.db.scalars(stmt).first() is not None

    def plan(self) -> list[Task]:
        version = self.get_playbook_version_for_task("hr-outreach", DEFAULT_PROMPT)
        stale_contacts = self.crm.db.scalars(select(Contact).where(Contact.relationship_stage.in_(REASON_BY_STAGE)))

        created: list[Task] = []
        for contact in stale_contacts:
            if self._has_open_task(contact):
                continue

            score = self.score_contact(contact)
            name = f"{contact.first_name} {contact.last_name}".strip()
            task = self.crm.create_task(
                title=f"HR follow-up ({contact.relationship_stage}): {name}",
                description=version.prompt,
                priority_score=score,
                assigned_agent=self.name,
                autonomy_level=self.default_autonomy,
                contact_id=contact.id,
                playbook_version_id=version.id,
            )
            self.crm.record_decision(
                agent=self.name,
                action="plan_followup",
                autonomy_level=task.autonomy_level.value,
                input_snapshot={"contact_id": str(contact.id), "stage": contact.relationship_stage, "score": score},
            )
            created.append(task)

            if task.autonomy_level in (AutonomyLevel.AUTO_WITH_NOTIFY, AutonomyLevel.FULL_AUTO):
                self.execute(task)

        return created

    def execute(self, task: Task) -> Interaction:
        prompt = task.playbook_version.prompt if task.playbook_version else DEFAULT_PROMPT
        contact = task.contact
        stage = contact.relationship_stage if contact else ""
        message = render_prompt(
            prompt,
            first_name=contact.first_name if contact else "there",
            reason=REASON_BY_STAGE.get(stage, "just checking in."),
        )

        interaction = self.crm.log_interaction(
            channel=InteractionChannel.EMAIL,
            direction=InteractionDirection.OUTBOUND,
            summary=message,
            contact_id=task.contact_id,
            task_id=task.id,
        )
        self.crm.complete_task(task, outcome=TaskOutcome.COMPLETED)
        self.crm.record_decision(
            agent=self.name,
            action="send_followup",
            autonomy_level=task.autonomy_level.value,
            input_snapshot={"task_id": str(task.id)},
            outcome="sent",
        )
        return interaction


@on("contact.stage_changed")
def _react_to_stage_change(crm: CRMService, payload: dict) -> None:
    """React the moment a contact's relationship_stage changes into a
    tracked stage, instead of waiting for the next plan() poll."""
    if payload.get("to_stage") not in REASON_BY_STAGE:
        return
    contact_id = payload.get("contact_id")
    if not contact_id:
        return

    contact = crm.contacts.get(uuid.UUID(contact_id))
    if contact is None:
        return

    agent = HRAgent(crm)
    if agent._has_open_task(contact):
        return

    version = agent.get_playbook_version_for_task("hr-outreach", DEFAULT_PROMPT)
    name = f"{contact.first_name} {contact.last_name}".strip()
    task = crm.create_task(
        title=f"HR follow-up ({contact.relationship_stage}): {name}",
        description=version.prompt,
        priority_score=agent.score_contact(contact),
        assigned_agent=agent.name,
        autonomy_level=agent.default_autonomy,
        contact_id=contact.id,
        playbook_version_id=version.id,
    )
    crm.record_decision(
        agent=agent.name,
        action="react_to_stage_change",
        autonomy_level=task.autonomy_level.value,
        input_snapshot={"contact_id": contact_id, "to_stage": payload.get("to_stage")},
    )
