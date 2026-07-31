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

Also implemented: a single text-command surface (Phase 3) at
`POST /command` — `{"text": "..."}` in, a plain-language `reply` out.
It's a small deterministic rule-based router (`app/command/interpreter.py`),
not an LLM, so it understands a fixed set of patterns today:

- `"what's on my plate"` / `"today's worklist"` — the ranked worklist.
- `"run the sales plan"` — runs an agent's `plan()` by name.
- `"approve task <id>"` — human approval → send → complete, same as
  the `/agents/.../approve` endpoint.
- `"how's Acme Corp doing"` / `"status of <name>"` — looks up
  companies/contacts/deals by name.

Voice is meant to sit in front of this unchanged: transcribe to text,
POST here, speak back `reply`. No speech-to-text/text-to-speech
provider is wired up yet (Phase 6) — that's a provider choice (Twilio,
Whisper, ...) for whenever real phone/voice access is needed.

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
