# FastAPI_new

Backend for an autonomous business AI agent ecosystem — the CRM-grade
data layer (contacts, companies, deals, tasks, interactions, events,
versioned playbooks, audit log) that specialist agents (marketing,
sales, HR, accounting, ...) and a voice/text command interface will be
built on top of. See `docs/BUSINESS_AI_ECOSYSTEM_PROMPT.md` for the
full vision and phased build plan — this repo currently implements
Phase 0 (data layer + CRUD API + migrations).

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
