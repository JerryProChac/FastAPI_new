from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class CommandRequest(BaseModel):
    text: str


class CommandResponse(BaseModel):
    intent: str
    ok: bool
    reply: str
    data: Any | None = None
