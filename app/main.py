from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import (
    agents,
    audit_logs,
    command,
    companies,
    contacts,
    deals,
    events,
    health,
    interactions,
    learning,
    playbooks,
    tasks,
    ui,
)
from app.core.config import settings
from app.core.scheduler import start_scheduler, stop_scheduler
from app.events import handlers  # noqa: F401  (import registers cross-cutting event reactions)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    if settings.LEARNING_CYCLE_INTERVAL_MINUTES:
        start_scheduler(interval_minutes=settings.LEARNING_CYCLE_INTERVAL_MINUTES)
    yield
    stop_scheduler()


app = FastAPI(title=settings.PROJECT_NAME, lifespan=lifespan)

app.include_router(health.router)
app.include_router(contacts.router)
app.include_router(companies.router)
app.include_router(deals.router)
app.include_router(tasks.router)
app.include_router(interactions.router)
app.include_router(events.router)
app.include_router(playbooks.router)
app.include_router(audit_logs.router)
app.include_router(agents.router)
app.include_router(command.router)
app.include_router(learning.router)
app.include_router(ui.router)
