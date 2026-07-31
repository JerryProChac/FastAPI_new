from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict


class PlaybookEvaluationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    playbook_id: uuid.UUID
    playbook_name: str
    agent: str
    status: str
    detail: str
    active_version: int
    active_success_rate: float | None
    challenger_version: int | None
    challenger_success_rate: float | None


class DigestRead(BaseModel):
    summary: str
