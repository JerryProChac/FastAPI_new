from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.enums import InteractionChannel, InteractionDirection

if TYPE_CHECKING:
    from app.models.contact import Contact


class Interaction(Base):
    __tablename__ = "interactions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    channel: Mapped[InteractionChannel] = mapped_column(SAEnum(InteractionChannel))
    direction: Mapped[InteractionDirection] = mapped_column(SAEnum(InteractionDirection))
    summary: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    contact_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contacts.id"), nullable=True)
    deal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deals.id"), nullable=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    contact: Mapped["Contact | None"] = relationship(back_populates="interactions")
