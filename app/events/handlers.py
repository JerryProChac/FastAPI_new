from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import select

from app.events.bus import on
from app.models import Task
from app.models.enums import DealStage, TaskStatus

if TYPE_CHECKING:
    from app.services.crm import CRMService

_CLOSED_STAGE_VALUES = {DealStage.WON.value, DealStage.LOST.value}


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
