import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.services.crm import CRMService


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


def test_completing_a_task_as_won_updates_the_deal_stage(client: TestClient) -> None:
    ctx = _make_deal(client)
    task = client.post("/agents/sales/plan").json()[0]

    client.post(f"/tasks/{task['id']}/complete", json={"outcome": "won"})

    deal = client.get(f"/deals/{ctx['deal']['id']}").json()
    assert deal["stage"] == "won"


def test_completing_a_task_as_lost_updates_the_deal_stage(client: TestClient) -> None:
    ctx = _make_deal(client)
    task = client.post("/agents/sales/plan").json()[0]

    client.post(f"/tasks/{task['id']}/complete", json={"outcome": "lost"})

    deal = client.get(f"/deals/{ctx['deal']['id']}").json()
    assert deal["stage"] == "lost"


def test_other_outcomes_do_not_change_the_deal_stage(client: TestClient) -> None:
    ctx = _make_deal(client)
    task = client.post("/agents/sales/plan").json()[0]

    client.post(f"/tasks/{task['id']}/complete", json={"outcome": "completed"})

    deal = client.get(f"/deals/{ctx['deal']['id']}").json()
    assert deal["stage"] == "lead"


def test_syncing_a_deal_already_at_the_target_stage_is_a_no_op(client: TestClient) -> None:
    ctx = _make_deal(client)
    client.patch(f"/deals/{ctx['deal']['id']}", json={"stage": "won"})
    task = client.post(
        "/tasks", json={"title": "Stray task", "deal_id": ctx["deal"]["id"]}
    ).json()

    client.post(f"/tasks/{task['id']}/complete", json={"outcome": "won"})

    audit = client.get("/audit-logs").json()
    syncs = [a for a in audit if a["action"] == "sync_deal_stage"]
    assert syncs == []


def test_winning_a_task_cancels_other_open_tasks_on_the_same_deal(
    client: TestClient, db_session_factory: sessionmaker
) -> None:
    ctx = _make_deal(client)
    winning_task = client.post("/agents/sales/plan").json()[0]

    # Simulate a second, independently-created open task on the same deal
    # (not reachable through the normal API, which guards against
    # duplicates — this proves the cascade cleans up even that case).
    db = db_session_factory()
    crm = CRMService(db)
    stray = crm.create_task(
        title="Stray follow-up", assigned_agent="sales", deal_id=uuid.UUID(ctx["deal"]["id"])
    )
    stray_id = stray.id
    db.close()

    client.post(f"/tasks/{winning_task['id']}/complete", json={"outcome": "won"})

    stray_after = client.get(f"/tasks/{stray_id}").json()
    assert stray_after["status"] == "cancelled"


def test_sync_is_recorded_to_the_audit_log(client: TestClient) -> None:
    ctx = _make_deal(client)
    task = client.post("/agents/sales/plan").json()[0]

    client.post(f"/tasks/{task['id']}/complete", json={"outcome": "won"})

    audit = client.get("/audit-logs").json()
    syncs = [a for a in audit if a["action"] == "sync_deal_stage"]
    assert len(syncs) == 1
    assert syncs[0]["input_snapshot"]["deal_id"] == ctx["deal"]["id"]
    assert syncs[0]["input_snapshot"]["outcome"] == "won"
