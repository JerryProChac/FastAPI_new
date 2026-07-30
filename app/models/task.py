from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.enums import AutonomyLevel, TaskOutcome, TaskStatus

if TYPE_CHECKING:
    from app.models.contact import Contact
    from app.models.deal import Deal
    from app.models.playbook import PlaybookVersion


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    status: Mapped[TaskStatus] = mapped_column(SAEnum(TaskStatus), default=TaskStatus.PENDING)
    priority_score: Mapped[float] = mapped_column(default=0.0)
    due_at: Mapped[datetime | None] = mapped_column(nullable=True)
    assigned_agent: Mapped[str | None] = mapped_column(String(100), nullable=True)
    autonomy_level: Mapped[AutonomyLevel] = mapped_column(SAEnum(AutonomyLevel), default=AutonomyLevel.SUGGEST_ONLY)
    outcome: Mapped[TaskOutcome | None] = mapped_column(SAEnum(TaskOutcome), nullable=True)
    contact_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contacts.id"), nullable=True)
    deal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("deals.id"), nullable=True)
    playbook_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("playbook_versions.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(nullable=True)

    contact: Mapped["Contact | None"] = relationship(back_populates="tasks")
    deal: Mapped["Deal | None"] = relationship(back_populates="tasks")
    playbook_version: Mapped["PlaybookVersion | None"] = relationship(back_populates="tasks")
