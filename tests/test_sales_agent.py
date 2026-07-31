from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.agents.sales import SalesAgent
from app.models.enums import AutonomyLevel
from app.services.crm import CRMService


def _make_deal(client: TestClient, *, value: float = 5000, probability: float = 0.4) -> dict:
    contact = client.post("/contacts", json={"first_name": "Jane", "last_name": "Doe"}).json()
    deal = client.post(
        "/deals",
        json={
            "title": "Acme renewal",
            "value": value,
            "probability": probability,
            "contact_id": contact["id"],
        },
    ).json()
    return deal


def test_unknown_agent_returns_404(client: TestClient) -> None:
    assert client.post("/agents/does-not-exist/plan").status_code == 404


def test_list_agents_includes_sales(client: TestClient) -> None:
    assert "sales" in client.get("/agents").json()


def test_plan_creates_prioritized_follow_up_and_seeds_playbook(client: TestClient) -> None:
    deal = _make_deal(client, value=5000, probability=0.4)

    tasks = client.post("/agents/sales/plan").json()

    assert len(tasks) == 1
    task = tasks[0]
    assert task["deal_id"] == deal["id"]
    assert task["assigned_agent"] == "sales"
    assert task["autonomy_level"] == "approve_to_send"
    assert task["status"] == "pending"
    assert task["priority_score"] == 20.0  # 5000 * 0.4 / 100

    playbooks = client.get("/playbooks").json()
    sales_playbooks = [p for p in playbooks if p["name"] == "sales-follow-up"]
    assert len(sales_playbooks) == 1
    versions = client.get(f"/playbooks/{sales_playbooks[0]['id']}/versions").json()
    assert len(versions) == 1
    assert versions[0]["is_active"] is True


def test_plan_does_not_duplicate_while_task_is_open(client: TestClient) -> None:
    _make_deal(client)

    first = client.post("/agents/sales/plan").json()
    second = client.post("/agents/sales/plan").json()

    assert len(first) == 1
    assert second == []


def test_approve_executes_and_logs_interaction(client: TestClient) -> None:
    deal = _make_deal(client)
    task = client.post("/agents/sales/plan").json()[0]

    interaction = client.post(f"/agents/sales/tasks/{task['id']}/approve")
    assert interaction.status_code == 200
    body = interaction.json()
    assert body["channel"] == "email"
    assert body["direction"] == "outbound"
    assert body["deal_id"] == deal["id"]
    assert "Jane" in body["summary"]

    completed = client.get(f"/tasks/{task['id']}").json()
    assert completed["status"] == "done"
    assert completed["outcome"] == "completed"

    audit = client.get("/audit-logs").json()
    actions = [a["action"] for a in audit]
    assert "plan_follow_up" in actions
    assert "send_follow_up" in actions


def test_approve_rejects_already_completed_task(client: TestClient) -> None:
    _make_deal(client)
    task = client.post("/agents/sales/plan").json()[0]

    ok = client.post(f"/agents/sales/tasks/{task['id']}/approve")
    assert ok.status_code == 200

    again = client.post(f"/agents/sales/tasks/{task['id']}/approve")
    assert again.status_code == 409


def test_full_autonomy_executes_immediately_during_plan(
    client: TestClient, db_session_factory: sessionmaker
) -> None:
    _make_deal(client)

    db = db_session_factory()
    crm = CRMService(db)
    agent = SalesAgent(crm)
    agent.default_autonomy = AutonomyLevel.FULL_AUTO

    tasks = agent.plan()
    assert len(tasks) == 1
    task_id = tasks[0].id
    db.close()

    completed = client.get(f"/tasks/{task_id}").json()
    assert completed["status"] == "done"
    assert completed["outcome"] == "completed"

    interactions = client.get("/interactions").json()
    assert len(interactions) == 1
