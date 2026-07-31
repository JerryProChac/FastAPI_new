#!/usr/bin/env python3
"""Quick tour of the business AI agent ecosystem, running locally.

Usage:
    # terminal 1
    uvicorn app.main:app --reload

    # terminal 2
    python scripts/demo.py

Uses only the standard library, so it runs with no extra installs beyond
what `pip install -r requirements-dev.txt` already gives you.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"


def call(method: str, path: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        method=method,
        headers={"content-type": "application/json"} if data else {},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            body = resp.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        print(f"  ! {method} {path} -> {exc.code}: {exc.read().decode()[:200]}")
        raise
    except urllib.error.URLError as exc:
        raise SystemExit(
            f"Couldn't reach {BASE} — is `uvicorn app.main:app --reload` running? ({exc})"
        ) from exc


def section(title: str) -> None:
    print(f"\n=== {title} ===")


def main() -> None:
    section("Health check")
    print(call("GET", "/health"))

    section("A new lead comes in")
    contact = call("POST", "/contacts", {"first_name": "Alicia", "last_name": "Nakamura"})
    company = call("POST", "/companies", {"name": "Northwind Traders", "domain": "northwind.io"})
    call("PATCH", f"/contacts/{contact['id']}", {"company_id": company["id"]})
    deal = call(
        "POST",
        "/deals",
        {
            "title": "Northwind - annual plan",
            "value": 18000,
            "probability": 0.4,
            "contact_id": contact["id"],
            "company_id": company["id"],
        },
    )
    print(f"Created deal '{deal['title']}' (stage: {deal['stage']})")

    section("Sales agent plans a follow-up")
    task = call("POST", "/agents/sales/plan")[0]
    print(f"Created task: {task['title']} (priority {task['priority_score']})")

    section("Approve it via plain text, not a direct API call")
    print(call("POST", "/command", {"text": f"approve task {task['id']}"})["reply"])
    print(call("POST", "/command", {"text": "what's on my plate today"})["reply"])

    section("Alicia replies — the system reacts on its own, no /plan call")
    call(
        "POST",
        "/interactions",
        {
            "channel": "email",
            "direction": "inbound",
            "summary": "This looks great, let's get on a call this week.",
            "contact_id": contact["id"],
            "deal_id": deal["id"],
        },
    )
    worklist = call("GET", "/tasks/worklist")
    for t in worklist:
        print(f" - {t['title']} (priority {t['priority_score']})")

    section("Close the deal by completing that task — no PATCH /deals call")
    call("POST", f"/tasks/{worklist[0]['id']}/complete", {"outcome": "won"})
    deal_after = call("GET", f"/deals/{deal['id']}")
    print(f"Deal stage is now: {deal_after['stage']}")

    section("Full audit trail for everything above")
    for a in call("GET", "/audit-logs"):
        print(f" - {a['agent']:8} {a['action']:20} {a['input_snapshot']}")

    section("HR agent, running independently")
    call("POST", "/contacts", {"first_name": "Devon", "last_name": "Osei", "relationship_stage": "onboarding"})
    hr_task = call("POST", "/agents/hr/plan")[0]
    print(call("POST", f"/agents/hr/tasks/{hr_task['id']}/approve")["summary"])

    section("Weekly digest")
    print(call("GET", "/learning/digest")["summary"])

    print(f"\nDone. Explore the interactive docs at {BASE}/docs")


if __name__ == "__main__":
    main()
