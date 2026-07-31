from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from app.agents.base import Agent, render_prompt
from app.agents.registry import register_agent
from app.models import Deal, Interaction, Task
from app.models.enums import (
    AutonomyLevel,
    DealStage,
    InteractionChannel,
    InteractionDirection,
    TaskOutcome,
    TaskStatus,
)

DEFAULT_PROMPT = (
    "Hi {first_name}, checking in on {deal_title} — is now still a good "
    "time to move forward? Happy to answer anything that's come up."
)

OPEN_STAGES = (DealStage.LEAD, DealStage.QUALIFIED, DealStage.PROPOSAL, DealStage.NEGOTIATION)


@register_agent
class SalesAgent(Agent):
    """Leads/pipeline follow-up: turns open deals into a prioritized,
    playbook-driven follow-up queue, and sends (with approval, by
    default) once a human — or a promoted autonomy level — says go."""

    name = "sales"

    def score_deal(self, deal: Deal) -> float:
        probability = deal.probability or 0.1
        score = float(deal.value) * probability
        if deal.next_action_due and deal.next_action_due <= datetime.utcnow():
            score += 500  # overdue next-action is the clearest urgency signal we have
        return round(score / 100, 2)

    def _has_open_task(self, deal: Deal) -> bool:
        stmt = select(Task).where(
            Task.deal_id == deal.id,
            Task.assigned_agent == self.name,
            Task.status.in_((TaskStatus.PENDING, TaskStatus.IN_PROGRESS)),
        )
        return self.crm.db.scalars(stmt).first() is not None

    def plan(self) -> list[Task]:
        version = self.get_playbook_version_for_task("sales-follow-up", DEFAULT_PROMPT)
        open_deals = self.crm.db.scalars(select(Deal).where(Deal.stage.in_(OPEN_STAGES)))

        created: list[Task] = []
        for deal in open_deals:
            if self._has_open_task(deal):
                continue

            score = self.score_deal(deal)
            task = self.crm.create_task(
                title=f"Follow up: {deal.title}",
                description=version.prompt,
                priority_score=score,
                due_at=deal.next_action_due,
                assigned_agent=self.name,
                autonomy_level=self.default_autonomy,
                contact_id=deal.contact_id,
                deal_id=deal.id,
                playbook_version_id=version.id,
            )
            self.crm.record_decision(
                agent=self.name,
                action="plan_follow_up",
                autonomy_level=task.autonomy_level.value,
                input_snapshot={"deal_id": str(deal.id), "score": score},
            )
            created.append(task)

            if task.autonomy_level in (AutonomyLevel.AUTO_WITH_NOTIFY, AutonomyLevel.FULL_AUTO):
                self.execute(task)

        return created

    def execute(self, task: Task) -> Interaction:
        prompt = task.playbook_version.prompt if task.playbook_version else DEFAULT_PROMPT
        message = render_prompt(
            prompt,
            first_name=task.contact.first_name if task.contact else "there",
            deal_title=task.deal.title if task.deal else "",
        )

        interaction = self.crm.log_interaction(
            channel=InteractionChannel.EMAIL,
            direction=InteractionDirection.OUTBOUND,
            summary=message,
            contact_id=task.contact_id,
            deal_id=task.deal_id,
            task_id=task.id,
        )
        self.crm.complete_task(task, outcome=TaskOutcome.COMPLETED)
        self.crm.record_decision(
            agent=self.name,
            action="send_follow_up",
            autonomy_level=task.autonomy_level.value,
            input_snapshot={"task_id": str(task.id)},
            outcome="sent",
        )
        return interaction
