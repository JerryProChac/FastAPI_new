from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.agents.hr import HRAgent
from app.models.enums import AutonomyLevel
from app.services.crm import CRMService


def _make_contact(client: TestClient, *, stage: str, first_name: str = "Jordan") -> dict:
    return client.post(
        "/contacts", json={"first_name": first_name, "last_name": "Kim", "relationship_stage": stage}
    ).json()


def test_hr_is_registered(client: TestClient) -> None:
    assert "hr" in client.get("/agents").json()


def test_plan_creates_follow_up_and_seeds_playbook(client: TestClient) -> None:
    contact = _make_contact(client, stage="onboarding")

    tasks = client.post("/agents/hr/plan").json()

    assert len(tasks) == 1
    task = tasks[0]
    assert task["contact_id"] == contact["id"]
    assert task["deal_id"] is None
    assert task["assigned_agent"] == "hr"
    assert task["autonomy_level"] == "approve_to_send"
    assert task["status"] == "pending"

    playbooks = client.get("/playbooks").json()
    hr_playbooks = [p for p in playbooks if p["name"] == "hr-outreach"]
    assert len(hr_playbooks) == 1
    assert hr_playbooks[0]["agent"] == "hr"


def test_plan_ignores_contacts_not_in_a_tracked_stage(client: TestClient) -> None:
    _make_contact(client, stage="new")
    assert client.post("/agents/hr/plan").json() == []


def test_plan_does_not_duplicate_while_task_is_open(client: TestClient) -> None:
    _make_contact(client, stage="review_due")

    first = client.post("/agents/hr/plan").json()
    second = client.post("/agents/hr/plan").json()

    assert len(first) == 1
    assert second == []


def test_review_due_scores_higher_than_onboarding(client: TestClient) -> None:
    _make_contact(client, stage="onboarding", first_name="Ann")
    _make_contact(client, stage="review_due", first_name="Bo")

    tasks = {t["title"]: t for t in client.post("/agents/hr/plan").json()}
    onboarding_score = next(t["priority_score"] for title, t in tasks.items() if "Ann" in title)
    review_score = next(t["priority_score"] for title, t in tasks.items() if "Bo" in title)

    assert review_score > onboarding_score


def test_approve_executes_and_logs_interaction(client: TestClient) -> None:
    contact = _make_contact(client, stage="onboarding")
    task = client.post("/agents/hr/plan").json()[0]

    interaction = client.post(f"/agents/hr/tasks/{task['id']}/approve")
    assert interaction.status_code == 200
    body = interaction.json()
    assert body["channel"] == "email"
    assert body["contact_id"] == contact["id"]
    assert "Jordan" in body["summary"]
    assert "onboarding checklist" in body["summary"]

    completed = client.get(f"/tasks/{task['id']}").json()
    assert completed["status"] == "done"
    assert completed["outcome"] == "completed"


def test_reachable_via_text_command(client: TestClient) -> None:
    _make_contact(client, stage="review_due")

    result = client.post("/command", json={"text": "run the hr plan"}).json()
    assert result["ok"] is True
    assert "hr" in result["reply"]
    assert len(result["data"]) == 1


def test_full_autonomy_executes_immediately_during_plan(
    client: TestClient, db_session_factory: sessionmaker
) -> None:
    _make_contact(client, stage="onboarding")

    db = db_session_factory()
    crm = CRMService(db)
    agent = HRAgent(crm)
    agent.default_autonomy = AutonomyLevel.FULL_AUTO

    tasks = agent.plan()
    assert len(tasks) == 1
    task_id = tasks[0].id
    db.close()

    completed = client.get(f"/tasks/{task_id}").json()
    assert completed["status"] == "done"
    assert completed["outcome"] == "completed"
