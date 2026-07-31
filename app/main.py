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
)
from app.core.config import settings

app = FastAPI(title=settings.PROJECT_NAME)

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
