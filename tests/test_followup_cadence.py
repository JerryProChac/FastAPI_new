from fastapi.testclient import TestClient


def _make_deal(client: TestClient) -> dict:
    company = client.post("/companies", json={"name": "Acme"}).json()
    contact = client.post(
        "/contacts", json={"first_name": "Jane", "last_name": "Doe", "company_id": company["id"]}
    ).json()
    deal = client.post(
        "/deals",
        json={
            "title": "Acme renewal",
            "value": 5000,
            "probability": 0.5,
            "contact_id": contact["id"],
            "company_id": company["id"],
        },
    ).json()
    return {"contact": contact, "deal": deal}


def _pending_task_for_deal(client: TestClient, deal_id: str) -> dict:
    tasks = [
        t for t in client.get("/tasks").json() if t["deal_id"] == deal_id and t["status"] == "pending"
    ]
    assert len(tasks) == 1
    return tasks[0]


def test_no_response_schedules_the_next_attempt(client: TestClient) -> None:
    ctx = _make_deal(client)
    task = client.post("/agents/sales/plan").json()[0]
    assert task["title"] == "Follow up: Acme renewal"
    assert task["due_at"] is None

    completed = client.post(f"/tasks/{task['id']}/complete", json={"outcome": "no_response"})
    assert completed.status_code == 200

    next_task = _pending_task_for_deal(client, ctx["deal"]["id"])
    assert next_task["title"] == "Follow up (attempt 2): Acme renewal"
    assert next_task["due_at"] is not None
    assert next_task["playbook_version_id"] == task["playbook_version_id"]


def test_cadence_stops_after_max_attempts(client: TestClient) -> None:
    ctx = _make_deal(client)
    task = client.post("/agents/sales/plan").json()[0]  # implicit attempt 1

    client.post(f"/tasks/{task['id']}/complete", json={"outcome": "no_response"})
    task = _pending_task_for_deal(client, ctx["deal"]["id"])
    assert task["title"] == "Follow up (attempt 2): Acme renewal"

    client.post(f"/tasks/{task['id']}/complete", json={"outcome": "no_response"})
    task = _pending_task_for_deal(client, ctx["deal"]["id"])
    assert task["title"] == "Follow up (attempt 3): Acme renewal"

    # attempt 4 would exceed MAX_FOLLOWUP_ATTEMPTS — nothing new gets created
    client.post(f"/tasks/{task['id']}/complete", json={"outcome": "no_response"})
    remaining = [
        t
        for t in client.get("/tasks").json()
        if t["deal_id"] == ctx["deal"]["id"] and t["status"] == "pending"
    ]
    assert remaining == []


def test_a_won_outcome_does_not_schedule_a_next_attempt(client: TestClient) -> None:
    ctx = _make_deal(client)
    task = client.post("/agents/sales/plan").json()[0]

    client.post(f"/tasks/{task['id']}/complete", json={"outcome": "won"})

    remaining = [
        t
        for t in client.get("/tasks").json()
        if t["deal_id"] == ctx["deal"]["id"] and t["status"] == "pending"
    ]
    assert remaining == []


def test_cadence_does_not_apply_to_non_sales_tasks(client: TestClient) -> None:
    contact = client.post(
        "/contacts", json={"first_name": "Priya", "relationship_stage": "onboarding"}
    ).json()
    task = client.post("/agents/hr/plan").json()[0]

    client.post(f"/tasks/{task['id']}/complete", json={"outcome": "no_response"})

    remaining = [
        t
        for t in client.get("/tasks").json()
        if t["contact_id"] == contact["id"] and t["status"] == "pending"
    ]
    assert remaining == []
