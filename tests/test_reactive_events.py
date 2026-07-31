from fastapi.testclient import TestClient


def _make_deal(client: TestClient, *, stage: str | None = None) -> dict:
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
    if stage:
        deal = client.patch(f"/deals/{deal['id']}", json={"stage": stage}).json()
    return {"company": company, "contact": contact, "deal": deal}


def _pending_task_titles(client: TestClient) -> list[str]:
    return [t["title"] for t in client.get("/tasks").json() if t["status"] == "pending"]


def test_inbound_reply_creates_an_immediate_sales_task(client: TestClient) -> None:
    ctx = _make_deal(client)

    response = client.post(
        "/interactions",
        json={
            "channel": "email",
            "direction": "inbound",
            "summary": "Sounds good, let's talk this week",
            "contact_id": ctx["contact"]["id"],
            "deal_id": ctx["deal"]["id"],
        },
    )
    assert response.status_code == 201

    titles = _pending_task_titles(client)
    assert any(t.startswith("Reply needed:") for t in titles)


def test_inbound_reply_does_not_duplicate_an_open_task(client: TestClient) -> None:
    ctx = _make_deal(client)
    client.post("/agents/sales/plan")  # creates "Follow up: ..." already

    client.post(
        "/interactions",
        json={
            "channel": "email",
            "direction": "inbound",
            "summary": "Any updates?",
            "contact_id": ctx["contact"]["id"],
            "deal_id": ctx["deal"]["id"],
        },
    )

    tasks = [t for t in client.get("/tasks").json() if t["deal_id"] == ctx["deal"]["id"]]
    assert len(tasks) == 1


def test_outbound_interaction_does_not_trigger_a_reactive_task(client: TestClient) -> None:
    ctx = _make_deal(client)

    client.post(
        "/interactions",
        json={
            "channel": "email",
            "direction": "outbound",
            "summary": "Following up",
            "contact_id": ctx["contact"]["id"],
            "deal_id": ctx["deal"]["id"],
        },
    )

    assert _pending_task_titles(client) == []


def test_inbound_interaction_without_a_deal_does_not_trigger(client: TestClient) -> None:
    ctx = _make_deal(client)

    client.post(
        "/interactions",
        json={
            "channel": "chat",
            "direction": "inbound",
            "summary": "Hi there",
            "contact_id": ctx["contact"]["id"],
        },
    )

    assert _pending_task_titles(client) == []


def test_inbound_reply_on_a_closed_deal_is_ignored(client: TestClient) -> None:
    ctx = _make_deal(client, stage="won")

    client.post(
        "/interactions",
        json={
            "channel": "email",
            "direction": "inbound",
            "summary": "Thanks again!",
            "contact_id": ctx["contact"]["id"],
            "deal_id": ctx["deal"]["id"],
        },
    )

    assert _pending_task_titles(client) == []


def test_contact_stage_change_creates_an_immediate_hr_task(client: TestClient) -> None:
    contact = client.post("/contacts", json={"first_name": "Priya", "last_name": "Nair"}).json()

    response = client.patch(f"/contacts/{contact['id']}", json={"relationship_stage": "review_due"})
    assert response.status_code == 200

    titles = _pending_task_titles(client)
    assert any(t.startswith("HR follow-up (review_due):") for t in titles)


def test_contact_stage_change_to_an_untracked_stage_is_ignored(client: TestClient) -> None:
    contact = client.post("/contacts", json={"first_name": "Priya"}).json()

    client.patch(f"/contacts/{contact['id']}", json={"relationship_stage": "active"})

    assert _pending_task_titles(client) == []


def test_contact_update_without_a_stage_change_does_not_refire(client: TestClient) -> None:
    contact = client.post(
        "/contacts", json={"first_name": "Priya", "relationship_stage": "new"}
    ).json()

    client.patch(f"/contacts/{contact['id']}", json={"relationship_stage": "new"})

    assert _pending_task_titles(client) == []
