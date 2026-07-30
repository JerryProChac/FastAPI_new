from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import InteractionChannel, InteractionDirection


class InteractionBase(BaseModel):
    channel: InteractionChannel
    direction: InteractionDirection
    summary: str | None = None
    contact_id: uuid.UUID | None = None
    deal_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None


class InteractionCreate(InteractionBase):
    pass


class InteractionRead(InteractionBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    occurred_at: datetime
