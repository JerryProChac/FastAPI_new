from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PlaybookBase(BaseModel):
    name: str
    agent: str


class PlaybookCreate(PlaybookBase):
    pass


class PlaybookRead(PlaybookBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime


class PlaybookVersionBase(BaseModel):
    prompt: str


class PlaybookVersionCreate(PlaybookVersionBase):
    pass


class PlaybookVersionRead(PlaybookVersionBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    playbook_id: uuid.UUID
    version: int
    is_active: bool
    is_challenger: bool
    success_count: int
    failure_count: int
    created_at: datetime
