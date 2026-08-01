# Master Build Prompt — Autonomous Business AI Agent Ecosystem

> Copy this whole document as the opening prompt to a Claude Code (or equivalent
> coding-agent) session when you're ready to build the next phase. It's written
> so an agent with no prior context can pick it up and know exactly what to do.
> Re-paste it (with the "Current phase" line edited) each time you resume work —
> treat it as the living spec, not a one-shot instruction.

---

## 1. Mission

Build an autonomous business-operations platform, running on this FastAPI
codebase, made of specialized AI agents (Marketing, Sales/Leads, HR,
Accounting, Customer Success, Operations) coordinated by a central
orchestrator. The end state: the owner, a seller, a marketer, or an
accountant never touches a mundane task. The system decides **who to
contact, when, what to do, and how**, executes it (or hands off a
single approval tap), learns from the outcome, and gets better on its
own — without a human re-writing its logic every time.

Everything is reachable by **voice or text command**, backed by a
CRM-grade database that is the single source of truth for every person,
company, deal, task, and interaction the business has ever had.

## 2. Non-negotiable properties

1. **Self-learning** — every agent action records an outcome (won,
   lost, ignored, replied, bounced, converted, no-show, error). Outcomes
   feed back into scoring models and prompt/playbook selection, not just
   into a dashboard nobody reads.
2. **Self-correcting** — when an action underperforms its own historical
   baseline (open rate, reply rate, close rate, task-completion rate),
   the system flags the responsible playbook/prompt, proposes a revised
   version, and (once trust is established) promotes it automatically.
   Every change is versioned and reversible.
3. **Self-growing** — adding a new capability (a new channel, a new
   agent, a new data source) should be a config/registration step, not a
   rewrite. The orchestrator discovers and routes to new agents/tools
   without hardcoded branches per feature.
4. **Human-safe autonomy ramp** — nothing starts fully autonomous.
   Every agent has an explicit autonomy level per action type:
   `suggest-only → approve-to-send → auto-with-notify → full-auto`.
   Irreversible or money/legal-impacting actions (sending an invoice,
   firing/hiring paperwork, large ad spend, contract terms) require
   human approval indefinitely unless the owner explicitly promotes them.
5. **Auditable** — every decision an agent makes must be explainable:
   what data it used, what rule/model fired, what it did, and what
   happened next. Store this as an append-only event log, not just logs
   in stdout.

## 3. System shape

```
                        ┌─────────────────────────┐
  Voice / Text command  │   Command Interface       │
  (owner, seller, ...)  │  (NLU intent → action)    │
                        └────────────┬──────────────┘
                                     │
                        ┌────────────▼──────────────┐
                        │   Orchestrator Agent        │
                        │ (routes intents & events to │
                        │  the right specialist agent,│
                        │  enforces autonomy levels,   │
                        │  owns the priority queue)    │
                        └────────────┬──────────────┘
             ┌───────────┬───────────┼───────────┬────────────┐
        ┌────▼───┐  ┌────▼───┐  ┌────▼───┐  ┌────▼───┐  ┌────▼───┐
        │Marketing│  │ Sales/  │  │  HR    │  │Accounting│ │Customer│
        │ Agent   │  │ Leads   │  │ Agent  │  │  Agent   │ │Success │
        └────┬───┘  └────┬───┘  └────┬───┘  └────┬───┘  └────┬───┘
             └───────────┴───────────┼───────────┴────────────┘
                                     │
                        ┌────────────▼──────────────┐
                        │   Core Data Layer (CRM)     │
                        │ Contacts / Companies / Deals │
                        │ Tasks / Interactions / Events│
                        └────────────┬──────────────┘
                                     │
                        ┌────────────▼──────────────┐
                        │  Learning & Feedback Loop    │
                        │ (outcome tracking, scoring,  │
                        │  playbook versioning, evals) │
                        └───────────────────────────────┘
```

## 4. Core data layer (build this first — everything depends on it)

Design a relational schema (Postgres, via SQLAlchemy/SQLModel) that behaves
like a lightweight CRM:

- **Contacts** — person-level record: identity, channel handles
  (phone/email/social), role, relationship stage, consent/opt-in status.
- **Companies/Accounts** — org-level record contacts roll up to.
- **Deals/Opportunities** — pipeline stage, value, probability, owner,
  next action, next action due date.
- **Tasks** — atomic unit of "something an agent or human should do,"
  always tied to a contact/deal, with priority score, due date, assigned
  agent, status, and outcome.
- **Interactions** — append-only log of every call, email, text,
  meeting, ad impression/click — the raw material the learning loop reads.
- **Events** — domain events (`lead.created`, `invoice.overdue`,
  `employee.onboarding_started`, `campaign.sent`) that agents subscribe to.
- **Playbooks/Prompts** — versioned, named strategies an agent can run
  ("cold lead follow-up v3"), with performance stats attached to each
  version so the learning loop can compare and promote.
- **Decisions/Audit log** — append-only: agent, input snapshot, action
  taken, autonomy level used, outcome (filled in later).

Expose this through a clean internal repository/service layer so agents
never write raw SQL — they call `crm.create_task(...)`,
`crm.log_interaction(...)`, etc. This is what makes the system "easy to
access by voice or text": the command interface and every agent share
one API surface.

## 5. Orchestrator + the "next best action" engine

This is the piece that answers *"who to call, when, what should be
done, how to get there."* Build it as a scoring/prioritization service
that:

- Continuously re-ranks open Tasks using: urgency (SLA/due date), value
  (deal size, customer LTV), likelihood of success (from the learning
  loop's model per playbook), and channel cost/effort.
- Turns the top of that ranked queue into a daily/real-time worklist:
  for humans that means "call these 5 people, in this order, here's
  why, here's the talking points"; for auto-eligible actions it means
  the relevant specialist agent just executes.
- Is itself a subscriber to the Events table, so a new event
  (`payment.failed`, `lead.replied`, `employee.review_due`) can spawn a
  Task without a human noticing the gap needed filling.

## 6. Specialist agents (each is a thin policy layer over the shared data/tool layer — don't duplicate infra per agent)

- **Marketing** — campaign planning, content drafting, send scheduling,
  A/B tracking, audience segmentation from CRM data, spend pacing.
- **Sales/Leads** — lead scoring, enrichment, routing, follow-up
  cadences, meeting scheduling, proposal drafting.
- **HR** — candidate screening/scheduling, onboarding checklists,
  review/PTO reminders, policy Q&A — keep hiring/firing actions at
  approve-to-send indefinitely.
- **Accounting** — invoicing, payment-reminder cadences, expense
  categorization, cash-flow flags — keep anything that moves money at
  approve-to-send indefinitely unless the owner promotes it.
- **Customer Success/Ops** — churn-risk detection, renewal outreach,
  support-ticket triage, satisfaction follow-ups.

Each agent should be implementable as: a set of tools (functions bound
to the CRM/service layer), one or more versioned playbooks/prompts, and
a policy config (`autonomy_level` per action type, escalation rules).

## 7. Command interface (voice/text)

- Text: a single `/command` (chat/SMS/Slack-style) endpoint that runs
  through intent classification → orchestrator → specialist agent →
  CRM, and returns a plain-language confirmation.
- Voice: same pipeline behind speech-to-text in, text-to-speech out —
  don't build a parallel logic path; voice is just a transport.
- Every command should resolve to one of: **query** ("what's on my
  plate today", "how's Acme Corp doing"), **command** ("call John
  tomorrow at 10", "send the overdue invoice to Acme"), or
  **delegation** ("handle Acme's renewal for me") — and delegation is
  exactly where autonomy-level policy is enforced.

## 8. Learning & feedback loop (what makes it "self-*")

- Every completed Task/Interaction writes an outcome back to its
  originating playbook version.
- A scheduled job (or event-triggered) aggregates outcomes per
  playbook/agent/action-type and compares against a rolling baseline.
- On sustained underperformance: auto-generate a challenger
  playbook/prompt variant, run it in shadow or small-percentage mode,
  and promote it only after it beats the incumbent by a defined margin
  — never swap the live strategy on a single data point.
- Surface a plain-language weekly digest ("here's what changed and
  why") so the humans stay in the loop on what the system learned, even
  when they never had to click anything.

## 9. Build order (don't attempt this in one pass)

1. **Phase 0 — Data layer**: CRM schema + service layer + basic CRUD
   API, tests, migrations.
2. **Phase 1 — Task/Event backbone**: Tasks, Events, Interactions,
   priority scoring, a simple worklist endpoint. No AI yet — prove the
   plumbing.
3. **Phase 2 — One agent, end to end**: pick Sales/Leads (highest
   leverage, clearest ROI) and wire it fully: playbook execution,
   approve-to-send flow, outcome logging.
4. **Phase 3 — Command interface**: text command endpoint against the
   Phase 2 agent only.
5. **Phase 4 — Learning loop**: outcome aggregation, playbook
   versioning/promotion for the one live agent.
6. **Phase 5 — Add remaining agents** one at a time, reusing the shared
   infra — this is the "self-growing" property proving itself out.
7. **Phase 6 — Voice transport**, autonomy-level promotion tooling for
   the owner, weekly digest.

## 10. Working agreement for the building agent

- Don't scaffold agents you're not implementing yet — an empty
  `hr_agent.py` with a TODO is worse than not creating the file.
- Every new capability needs a test proving the behavior, not just that
  it imports.
- Keep autonomy defaults conservative (`suggest-only` or
  `approve-to-send`) for anything new; the owner promotes autonomy
  explicitly, the system never grants itself more trust.
- Prefer extending the shared CRM/service layer over giving an
  individual agent its own storage or bespoke integration.
- **Current phase:** All of Phases 0 through 6 are done:
  - `app/models`, `app/services/crm.py` — the data layer.
  - `app/events/bus.py` — a small in-process pub/sub (`on(event_type)`
    decorator, `dispatch`). `CRMService.log_event` calls `dispatch`
    after persisting the event, so anything already calling
    `log_event`/`log_interaction` gets reactive subscribers for free.
    Reactions wired so far, all deliberately scoped to *transitions*
    (PATCH), not creation — reacting on create would double up with
    the existing `plan()` tests that create-then-plan in one step:
    - An inbound interaction on an open deal immediately creates a
      sales follow-up task (`app/agents/sales.py` `_react_to_reply`).
    - A contact's `relationship_stage` PATCHing into
      `onboarding`/`review_due` immediately creates the matching HR
      task (`app/agents/hr.py` `_react_to_stage_change`, triggered by
      a `contact.stage_changed` event logged from the PATCH route).
    - A deal's `stage` PATCHing to `won`/`lost` immediately cancels
      any of its still-open tasks (`app/events/handlers.py`
      `_cancel_open_tasks_for_closed_deal`, via the new
      `CRMService.cancel_task` — deliberately doesn't touch playbook
      success/failure counts, and is recorded to `/audit-logs` like
      any other agent decision).
    - A sales task completed with outcome `no_response` schedules the
      next follow-up attempt ~3 days out
      (`app/agents/sales.py` `_schedule_next_attempt_on_no_response`),
      capped at `MAX_FOLLOWUP_ATTEMPTS` (3) — a real cadence instead
      of a single nudge, without nagging a dead lead forever.
    - A task completed with outcome `won`/`lost` immediately moves its
      linked deal to that stage (`app/events/handlers.py`
      `_sync_deal_stage_from_task_outcome`) — closing a task is what a
      seller actually does, so the pipeline shouldn't need a second,
      manual `PATCH /deals/{id}` to catch up. This logs
      `deal.stage_changed` itself, so it cascades straight into the
      cancellation reaction above in the same step.
  - `app/agents/` — the `Agent` base class + registry, `SalesAgent`
    (deals → follow-up tasks), and `HRAgent` (contacts in an
    `onboarding`/`review_due` stage → follow-up tasks), both wired at
    `POST /agents/{name}/plan` and `POST /agents/{name}/tasks/{id}/approve`.
    Adding `HRAgent` took zero schema changes and zero orchestrator/route
    changes — a subclass plus `@register_agent` was the whole
    integration, confirming the registry pattern actually generalizes
    rather than being sales-shaped in disguise.
  - `app/command/actions.py` — the shared execution layer (worklist
    query, run an agent's plan, approve a task, look up by name) that
    both command parsers below dispatch to; parsing and execution are
    intentionally decoupled.
  - `app/command/interpreter.py` — `POST /command`'s always-available
    rule-based grammar, and the top-level `interpret_command()` dispatcher.
  - `app/command/llm_interpreter.py` — the LLM-backed parser, active
    only when `ANTHROPIC_API_KEY` is set: one forced tool call
    classifies intent, then hands off to `app/command/actions.py`.
    Falls back to the rule-based grammar on any API error or refusal —
    `/command` never breaks because of the model.
  - `app/learning/` — `evaluator.py` runs the self-correcting cycle
    (`POST /learning/run`): promotes a challenger playbook version that
    beats the incumbent by a margin, retires one that falls behind,
    spins up a new challenger for a version with a sustained-low
    success rate, and never acts below a minimum sample size.
    `digest.py` (`GET /learning/digest`) is the plain-language weekly
    summary. `challenger.py`'s variant generation is a naive rule-based
    rewrite — the one piece that's still an explicit placeholder for a
    real LLM call. New tasks already split 80/20 between a playbook's
    active and challenger versions (`Agent.get_playbook_version_for_task`)
    so a challenger earns real outcome data before any promotion
    decision touches it. This applies to both agents' playbooks.
  - `app/core/scheduler.py` — an opt-in APScheduler job (enabled via
    `LEARNING_CYCLE_INTERVAL_MINUTES`, wired through the FastAPI
    lifespan) that calls `run_learning_cycle` on an interval instead of
    needing something external to hit `POST /learning/run`.
  - `app/web/index.html` + `app/api/routes/ui.py` — a single-page
    dashboard served at `GET /`: command bar, live worklist with
    one-click approve, open deals, quick-add forms, recent activity,
    and the digest, all as a thin client over the same JSON API. Zero
    external dependencies (no CDN, no JS framework) — deliberately, so
    it renders in network-restricted environments too, unlike the
    auto-generated `/docs` page which needs `cdn.jsdelivr.net`.

  What's still explicitly out of scope: real speech-to-text/
  text-to-speech (no audio path exists yet; `/command` is text-in/
  text-out and voice is meant to sit in front of it unchanged once an
  STT/TTS provider is chosen), and event reactions beyond the five
  wired above — a `task.completed` outcome of `replied`/`failed`
  doesn't trigger anything yet, and HR has no analogous cadence for a
  contact that doesn't respond. Next up: a third agent (marketing,
  accounting, ...) to keep proving the registry scales, or widening
  event coverage further (e.g. an HR cadence, or reacting to a deal
  stalling with no activity for N days).
