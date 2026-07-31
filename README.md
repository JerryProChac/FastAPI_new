# FastAPI_new

Backend for an autonomous business AI agent ecosystem — the CRM-grade
data layer (contacts, companies, deals, tasks, interactions, events,
versioned playbooks, audit log) that specialist agents (marketing,
sales, HR, accounting, ...) and a voice/text command interface are
built on top of. See `docs/BUSINESS_AI_ECOSYSTEM_PROMPT.md` for the
full vision and phased build plan.

Implemented so far: the data layer + CRUD API (Phase 0), and a first
specialist agent — Sales/Leads — wired end to end on the shared
`Agent` framework in `app/agents/` (Phase 2):

- `GET /agents` — which agents are registered.
- `POST /agents/sales/plan` — scores open deals and creates
  prioritized follow-up tasks against the active `sales-follow-up`
  playbook (auto-seeded on first run).
- `POST /agents/sales/tasks/{id}/approve` — human-in-the-loop approval
  that sends the follow-up, logs the interaction, and completes the
  task. Every plan/send decision is recorded to `/audit-logs`.

Adding another agent (marketing, HR, ...) means subclassing `Agent`
and adding `@register_agent` — no orchestrator or route changes
needed.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Database

Defaults to a local SQLite file (`crm.db`); set `DATABASE_URL` to point
at Postgres or another SQLAlchemy-supported database instead.

```bash
alembic upgrade head
```

After changing a model in `app/models/`, generate a new migration:

```bash
alembic revision --autogenerate -m "describe the change"
```

## Run

```bash
uvicorn app.main:app --reload
```

Interactive API docs are then available at `/docs`.

## Test

```bash
pytest
```
