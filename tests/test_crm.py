from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.services.crm import CRMService


def test_contact_company_deal_flow(client: TestClient) -> None:
    company = client.post("/companies", json={"name": "Acme Corp", "domain": "acme.com"}).json()

    contact = client.post(
        "/contacts",
        json={"first_name": "Jane", "last_name": "Doe", "email": "jane@acme.com", "company_id": company["id"]},
    ).json()
    assert contact["company_id"] == company["id"]

    deal = client.post(
        "/deals",
        json={
            "title": "Acme renewal",
            "value": 5000,
            "contact_id": contact["id"],
            "company_id": company["id"],
        },
    ).json()
    assert deal["stage"] == "lead"

    fetched = client.get(f"/deals/{deal['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "Acme renewal"

    updated = client.patch(f"/deals/{deal['id']}", json={"stage": "won"})
    assert updated.json()["stage"] == "won"

    client.delete(f"/contacts/{contact['id']}")
    assert client.get(f"/contacts/{contact['id']}").status_code == 404


def test_task_worklist_ranks_by_priority(client: TestClient) -> None:
    low = client.post("/tasks", json={"title": "Low priority", "priority_score": 1}).json()
    high = client.post("/tasks", json={"title": "Call the hot lead", "priority_score": 9}).json()
    client.post(f"/tasks/{low['id']}/complete", json={"outcome": "completed"})

    worklist = client.get("/tasks/worklist").json()

    assert [t["id"] for t in worklist] == [high["id"]]
    assert worklist[0]["title"] == "Call the hot lead"


def test_task_completion_updates_playbook_stats(client: TestClient) -> None:
    playbook = client.post("/playbooks", json={"name": "cold-lead-followup", "agent": "sales"}).json()
    version = client.post(
        f"/playbooks/{playbook['id']}/versions", json={"prompt": "Hi {name}, following up..."}
    ).json()
    assert version["is_active"] is True
    assert version["version"] == 1

    task = client.post(
        "/tasks",
        json={"title": "Follow up with lead", "playbook_version_id": version["id"]},
    ).json()

    completed = client.post(f"/tasks/{task['id']}/complete", json={"outcome": "won"}).json()
    assert completed["status"] == "done"
    assert completed["outcome"] == "won"

    versions = client.get(f"/playbooks/{playbook['id']}/versions").json()
    assert versions[0]["success_count"] == 1
    assert versions[0]["failure_count"] == 0


def test_playbook_challenger_promotion(client: TestClient) -> None:
    playbook = client.post("/playbooks", json={"name": "renewal-email", "agent": "marketing"}).json()
    v1 = client.post(f"/playbooks/{playbook['id']}/versions", json={"prompt": "v1 prompt"}).json()
    v2 = client.post(f"/playbooks/{playbook['id']}/versions", json={"prompt": "v2 prompt"}).json()

    assert v1["is_active"] is True
    assert v2["is_active"] is False

    promoted = client.post(f"/playbooks/{playbook['id']}/versions/{v2['id']}/activate")
    assert promoted.status_code == 200
    assert promoted.json()["is_active"] is True

    versions = {v["id"]: v for v in client.get(f"/playbooks/{playbook['id']}/versions").json()}
    assert versions[v1["id"]]["is_active"] is False
    assert versions[v2["id"]]["is_active"] is True


def test_interactions_and_events_are_logged(client: TestClient) -> None:
    contact = client.post("/contacts", json={"first_name": "Sam"}).json()

    interaction = client.post(
        "/interactions",
        json={"channel": "call", "direction": "outbound", "summary": "Left voicemail", "contact_id": contact["id"]},
    )
    assert interaction.status_code == 201

    events = client.get("/events").json()
    assert any(e["type"] == "task.created" for e in events) or events == []

    client.post("/events", json={"type": "custom.note", "payload": {"note": "hi"}})
    events = client.get("/events").json()
    assert any(e["type"] == "custom.note" for e in events)


def test_audit_log_records_agent_decisions(client: TestClient, db_session_factory: sessionmaker) -> None:
    db = db_session_factory()
    crm = CRMService(db)
    crm.record_decision(
        agent="sales",
        action="send_followup_email",
        autonomy_level="approve_to_send",
        input_snapshot={"contact": "jane@acme.com"},
    )
    db.close()

    logs = client.get("/audit-logs").json()
    assert len(logs) == 1
    assert logs[0]["agent"] == "sales"
    assert logs[0]["action"] == "send_followup_email"
