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


def test_closing_a_deal_as_won_cancels_its_open_sales_task(client: TestClient) -> None:
    ctx = _make_deal(client)
    task_id = client.post("/agents/sales/plan").json()[0]["id"]
    assert client.get(f"/tasks/{task_id}").json()["status"] == "pending"

    response = client.patch(f"/deals/{ctx['deal']['id']}", json={"stage": "won"})
    assert response.status_code == 200

    assert client.get(f"/tasks/{task_id}").json()["status"] == "cancelled"


def test_closing_a_deal_as_lost_also_cancels_open_tasks(client: TestClient) -> None:
    ctx = _make_deal(client)
    task_id = client.post("/agents/sales/plan").json()[0]["id"]

    client.patch(f"/deals/{ctx['deal']['id']}", json={"stage": "lost"})

    assert client.get(f"/tasks/{task_id}").json()["status"] == "cancelled"


def test_closing_a_deal_with_no_open_tasks_is_a_no_op(client: TestClient) -> None:
    ctx = _make_deal(client)

    response = client.patch(f"/deals/{ctx['deal']['id']}", json={"stage": "won"})

    assert response.status_code == 200


def test_a_non_terminal_stage_change_does_not_cancel_open_tasks(client: TestClient) -> None:
    ctx = _make_deal(client)
    task_id = client.post("/agents/sales/plan").json()[0]["id"]

    client.patch(f"/deals/{ctx['deal']['id']}", json={"stage": "qualified"})

    assert client.get(f"/tasks/{task_id}").json()["status"] == "pending"


def test_cancelling_a_task_does_not_affect_playbook_stats(client: TestClient) -> None:
    ctx = _make_deal(client)
    client.post("/agents/sales/plan")

    client.patch(f"/deals/{ctx['deal']['id']}", json={"stage": "lost"})

    playbooks = client.get("/playbooks").json()
    sales_playbook = next(p for p in playbooks if p["name"] == "sales-follow-up")
    versions = client.get(f"/playbooks/{sales_playbook['id']}/versions").json()
    assert versions[0]["success_count"] == 0
    assert versions[0]["failure_count"] == 0


def test_cancellation_is_recorded_to_the_audit_log(client: TestClient) -> None:
    ctx = _make_deal(client)
    task_id = client.post("/agents/sales/plan").json()[0]["id"]

    client.patch(f"/deals/{ctx['deal']['id']}", json={"stage": "won"})

    audit = client.get("/audit-logs").json()
    cancellations = [a for a in audit if a["action"] == "cancel_stale_task"]
    assert len(cancellations) == 1
    assert cancellations[0]["agent"] == "sales"
    assert cancellations[0]["input_snapshot"]["task_id"] == task_id
