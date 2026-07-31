from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import select

from app.events.bus import on
from app.models import Task
from app.models.enums import DealStage, TaskOutcome, TaskStatus

if TYPE_CHECKING:
    from app.services.crm import CRMService

_CLOSED_STAGE_VALUES = {DealStage.WON.value, DealStage.LOST.value}
_OUTCOME_TO_STAGE = {
    TaskOutcome.WON.value: DealStage.WON,
    TaskOutcome.LOST.value: DealStage.LOST,
}


@on("deal.stage_changed")
def _cancel_open_tasks_for_closed_deal(crm: CRMService, payload: dict) -> None:
    """A deal that's won or lost doesn't need any more follow-up. Cancel
    whatever's still open for it instead of leaving stale tasks for a
    human — or another agent's next plan() poll — to notice and clean
    up manually."""
    if payload.get("to_stage") not in _CLOSED_STAGE_VALUES:
        return
    deal_id = payload.get("deal_id")
    if not deal_id:
        return

    to_stage = payload.get("to_stage")
    stmt = select(Task).where(
        Task.deal_id == uuid.UUID(deal_id),
        Task.status.in_((TaskStatus.PENDING, TaskStatus.IN_PROGRESS)),
    )
    for task in crm.db.scalars(stmt):
        crm.cancel_task(task, reason=f"deal closed ({to_stage})")
        crm.record_decision(
            agent=task.assigned_agent or "system",
            action="cancel_stale_task",
            autonomy_level="full_auto",
            input_snapshot={"task_id": str(task.id), "deal_id": deal_id, "to_stage": to_stage},
            outcome="cancelled",
        )


@on("task.completed")
def _sync_deal_stage_from_task_outcome(crm: CRMService, payload: dict) -> None:
    """A task's won/lost outcome is the clearest signal there is that the
    deal itself just closed — reflect that on the deal automatically
    instead of relying on someone to separately PATCH the deal's stage.
    Updating the stage here logs deal.stage_changed, which is what lets
    _cancel_open_tasks_for_closed_deal (above) clean up any other open
    tasks on the same deal as a natural side effect."""
    target_stage = _OUTCOME_TO_STAGE.get(payload.get("outcome"))
    if target_stage is None:
        return
    task_id = payload.get("task_id")
    if not task_id:
        return

    task = crm.tasks.get(uuid.UUID(task_id))
    if task is None or task.deal_id is None:
        return

    deal = task.deal
    if deal is None or deal.stage == target_stage:
        return

    previous_stage = deal.stage
    crm.deals.update(deal, stage=target_stage)
    crm.log_event(
        "deal.stage_changed",
        {"deal_id": str(deal.id), "from_stage": previous_stage.value, "to_stage": target_stage.value},
    )
    crm.record_decision(
        agent=task.assigned_agent or "system",
        action="sync_deal_stage",
        autonomy_level="full_auto",
        input_snapshot={"deal_id": str(deal.id), "task_id": task_id, "outcome": payload.get("outcome")},
    )
