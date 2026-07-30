from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent: str
    action: str
    autonomy_level: str
    input_snapshot: dict
    outcome: str | None
    created_at: datetime
