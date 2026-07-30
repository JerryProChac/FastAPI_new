from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import DealStage


class DealBase(BaseModel):
    title: str
    stage: DealStage = DealStage.LEAD
    value: float = 0
    probability: float = 0.0
    owner: str | None = None
    next_action: str | None = None
    next_action_due: datetime | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None


class DealCreate(DealBase):
    pass


class DealUpdate(BaseModel):
    title: str | None = None
    stage: DealStage | None = None
    value: float | None = None
    probability: float | None = None
    owner: str | None = None
    next_action: str | None = None
    next_action_due: datetime | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None


class DealRead(DealBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
