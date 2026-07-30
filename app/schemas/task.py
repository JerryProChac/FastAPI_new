from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import AutonomyLevel, TaskOutcome, TaskStatus


class TaskBase(BaseModel):
    title: str
    description: str | None = None
    priority_score: float = 0.0
    due_at: datetime | None = None
    assigned_agent: str | None = None
    autonomy_level: AutonomyLevel = AutonomyLevel.SUGGEST_ONLY
    contact_id: uuid.UUID | None = None
    deal_id: uuid.UUID | None = None
    playbook_version_id: uuid.UUID | None = None


class TaskCreate(TaskBase):
    pass


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: TaskStatus | None = None
    priority_score: float | None = None
    due_at: datetime | None = None
    assigned_agent: str | None = None
    autonomy_level: AutonomyLevel | None = None
    contact_id: uuid.UUID | None = None
    deal_id: uuid.UUID | None = None
    playbook_version_id: uuid.UUID | None = None


class TaskComplete(BaseModel):
    outcome: TaskOutcome


class TaskRead(TaskBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: TaskStatus
    outcome: TaskOutcome | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
