# FastAPI_new

Backend for an autonomous business AI agent ecosystem — the CRM-grade
data layer (contacts, companies, deals, tasks, interactions, events,
versioned playbooks, audit log) that specialist agents (marketing,
sales, HR, accounting, ...) and a voice/text command interface are
built on top of. See `docs/BUSINESS_AI_ECOSYSTEM_PROMPT.md` for the
full vision and phased build plan.

Implemented so far: the data layer + CRUD API (Phase 0), and two
specialist agents wired end to end on the shared `Agent` framework in
`app/agents/` (Phase 2 + Phase 5):

- `GET /agents` — which agents are registered (`["hr", "sales"]`).
- **Sales/Leads** (`app/agents/sales.py`) — scores open deals and
  creates prioritized follow-up tasks against the active
  `sales-follow-up` playbook.
- **HR** (`app/agents/hr.py`) — scores contacts sitting in an
  `onboarding` or `review_due` stage and creates follow-up tasks
  against the active `hr-outreach` playbook. No hiring/firing action
  lives here — those stay manual regardless of autonomy level.
- `POST /agents/{name}/plan` — runs an agent's planning pass.
- `POST /agents/{name}/tasks/{id}/approve` — human-in-the-loop approval
  that sends the follow-up, logs the interaction, and completes the
  task. Every plan/send decision is recorded to `/audit-logs`.

Adding the HR agent required zero schema changes and zero changes to
the orchestrator, routes, or command interpreter — subclassing `Agent`
and adding `@register_agent` was the entire integration, which is what
"self-growing" is meant to mean in practice. The next agent (marketing,
accounting, ...) follows the same path.

Also implemented (Phase 1): agents react to things happening instead
of only finding out on their next `plan()` poll. `app/events/bus.py`
is a small in-process pub/sub — `CRMService.log_event` dispatches to
any handler registered against that event type via `@on("...")`.
Reactions wired today:

- Logging an **inbound** interaction on an open deal
  (`POST /interactions`) immediately creates a `"Reply needed: ..."`
  sales task — you don't have to wait for the next
  `/agents/sales/plan` to notice the lead replied.
- Patching a contact's `relationship_stage` into `onboarding` or
  `review_due` (`PATCH /contacts/{id}`) immediately creates the
  matching HR follow-up task.
- Patching a deal's `stage` to `won` or `lost` (`PATCH /deals/{id}`)
  immediately **cancels** any of its still-open follow-up tasks
  (`CRMService.cancel_task`, `app/events/handlers.py`) — nothing sits
  stale in a worklist for a deal that's already closed. Cancellation
  never touches playbook success/failure counts (it's not a signal
  the playbook worked or didn't), and every cancellation is recorded
  to `/audit-logs` just like any other agent decision.
- A sales task completed with outcome `no_response` automatically
  schedules the next follow-up attempt ~3 days out
  (`app/agents/sales.py` `_schedule_next_attempt_on_no_response`) — a
  real cadence instead of a one-shot nudge. Capped at
  `MAX_FOLLOWUP_ATTEMPTS` (3) so it can't nag a dead lead forever.
- Completing a task with outcome `won` or `lost`
  (`POST /tasks/{id}/complete`) automatically moves the linked deal to
  that stage (`app/events/handlers.py`
  `_sync_deal_stage_from_task_outcome`) — closing out a task is what a
  seller actually does, so the pipeline shouldn't need a second, manual
  `PATCH /deals/{id}` to catch up. This logs `deal.stage_changed`
  itself, so it cascades straight into the cancellation reaction above
  and cleans up any other open tasks on that deal in the same step.

All of these skip cleanly (no duplicate, no error) when a task's already open,
the deal's already closed, or the interaction was outbound (the
agent's own send) — see `app/agents/sales.py` /
`app/agents/hr.py` for the handlers themselves.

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
POST here, speak back `reply`.

Also implemented (Phase 6): an optional LLM-backed parser
(`app/command/llm_interpreter.py`) that replaces the fixed grammar
above with genuine natural-language understanding. It's inactive by
default — set `ANTHROPIC_API_KEY` (and optionally `COMMAND_LLM_MODEL`,
default `claude-opus-5`) to turn it on. It makes one forced tool call
that classifies the command into the same four actions the rule-based
grammar supports, then dispatches to the exact same execution code
(`app/command/actions.py`) — the LLM only chooses *what* to do, never
executes anything itself. Any API failure or safety refusal falls back
to the deterministic grammar automatically, so `/command` never breaks
because of the model. Real speech-to-text/text-to-speech is still an
open provider choice (Twilio, Whisper, ...) for whenever phone/voice
access is needed — nothing in this backend does audio yet.

Also implemented: the self-correcting learning loop (Phase 4), in
`app/learning/`:

- `POST /learning/run` — for each playbook, compares its active
  version against a challenger under test (if any) and promotes,
  retires, or spins up a new challenger. Never acts on fewer than 5
  outcomes, and only promotes/retires past a 10-percentage-point
  margin — no strategy swap happens on a single data point. Meant to
  be hit on a schedule (a cron calling this endpoint); no scheduler is
  wired into this backend yet.
- `GET /learning/digest` — a plain-language weekly summary of
  completed-task activity per agent and each playbook's current
  success rate (and challenger status, if one's running).
- New tasks are already routed 80/20 to the active/challenger version
  (`Agent.get_playbook_version_for_task` in `app/agents/base.py`), so a
  challenger earns its own outcome stats without ever fully replacing
  the incumbent until `/learning/run` says it's proven better.
- Challenger prompts are generated by a naive rule-based rewrite
  (`app/learning/challenger.py`) — a placeholder for real LLM-driven
  variant generation later; every other part of the loop (shadow
  traffic, promotion, retirement, audit trail) is unaffected by
  swapping that one function out.

Also implemented (Phase 6): an opt-in scheduler (`app/core/scheduler.py`,
APScheduler) that calls `run_learning_cycle` on a fixed interval instead
of needing a human or external cron to hit `POST /learning/run`. Off by
default — set `LEARNING_CYCLE_INTERVAL_MINUTES` (e.g. `60`) to enable
it; the app's FastAPI lifespan starts/stops it with the process.

## Configuration

All optional, all off/default until set:

| Env var | Default | Effect |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./crm.db` | Any SQLAlchemy-supported database. |
| `ANTHROPIC_API_KEY` | unset | Enables the LLM-backed command parser. |
| `COMMAND_LLM_MODEL` | `claude-opus-5` | Model used for command parsing when the key above is set. |
| `LEARNING_CYCLE_INTERVAL_MINUTES` | unset | Enables the background scheduler for `run_learning_cycle`. |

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

## Try it

With the server running (above), in a second terminal:

```bash
python scripts/demo.py
```

Walks a full scenario end to end against your running server — a lead
comes in, the sales agent plans a follow-up, you approve it by typing
a plain-English command instead of calling the API directly, the lead
replies and the system reacts on its own (no re-running the plan), the
deal closes itself the moment you mark the task won, and the HR agent
runs the same loop independently. Prints the full audit trail and the
weekly digest at the end. Stdlib only — no extra installs needed.

## Web dashboard

With the server running, open **http://127.0.0.1:8000/** in a browser
for a single-page dashboard (`app/web/index.html`, served by
`app/api/routes/ui.py`) — plain HTML/CSS/JS, no build step, no
external CDN or JS framework, dark-mode aware. It's a thin client over
the same JSON API everything else uses:

- The command bar — type anything `/command` understands and see the
  reply inline.
- The live worklist, with one-click **Approve**.
- Open deals at a glance.
- Quick-add forms for a contact and a deal, so you can generate real
  data to play with immediately.
- Recent activity (audit log) and the weekly digest, with a button to
  run the learning cycle on demand.
- One "Run plan" button per registered agent.

Worklist and activity auto-refresh every 8 seconds; everything else
updates immediately after the action that changed it.

## Test

```bash
pytest
```
