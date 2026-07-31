from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.learning.digest import weekly_digest
from app.learning.evaluator import run_learning_cycle
from app.models import Playbook, PlaybookVersion
from app.services.crm import CRMService


def _seed_playbook(
    crm: CRMService, *, name: str = "sales-follow-up", agent: str = "sales", success: int, failure: int
) -> tuple[Playbook, PlaybookVersion]:
    playbook = crm.playbooks.create(name=name, agent=agent)
    version = crm.playbook_versions.create(
        playbook_id=playbook.id,
        version=1,
        prompt="Hi {first_name}",
        is_active=True,
        success_count=success,
        failure_count=failure,
    )
    return playbook, version


def test_insufficient_data_takes_no_action(db_session_factory: sessionmaker) -> None:
    db = db_session_factory()
    crm = CRMService(db)
    _seed_playbook(crm, success=1, failure=1)

    results = run_learning_cycle(crm)
    db.close()

    assert len(results) == 1
    assert results[0].status == "insufficient_data"
    assert results[0].challenger_version is None


def test_healthy_playbook_takes_no_action(db_session_factory: sessionmaker) -> None:
    db = db_session_factory()
    crm = CRMService(db)
    _seed_playbook(crm, success=8, failure=2)  # 80%, well above the floor

    results = run_learning_cycle(crm)
    db.close()

    assert results[0].status == "healthy"


def test_generates_challenger_on_sustained_underperformance(db_session_factory: sessionmaker) -> None:
    db = db_session_factory()
    crm = CRMService(db)
    _seed_playbook(crm, success=1, failure=9)  # 10% success rate, below the 20% floor

    results = run_learning_cycle(crm)
    db.close()

    assert results[0].status == "challenger_generated"
    assert results[0].challenger_version == 2
    assert results[0].challenger_success_rate is None  # no outcomes yet


def test_promotes_challenger_that_clears_the_margin(db_session_factory: sessionmaker) -> None:
    db = db_session_factory()
    crm = CRMService(db)
    playbook, _active = _seed_playbook(crm, success=2, failure=8)  # 20%
    crm.playbook_versions.create(
        playbook_id=playbook.id,
        version=2,
        prompt="challenger",
        is_active=False,
        is_challenger=True,
        success_count=8,
        failure_count=2,  # 80%
    )

    results = run_learning_cycle(crm)
    db.close()

    assert results[0].status == "promoted"
    assert results[0].active_version == 2


def test_retires_challenger_that_underperforms(db_session_factory: sessionmaker) -> None:
    db = db_session_factory()
    crm = CRMService(db)
    playbook, _active = _seed_playbook(crm, success=6, failure=4)  # 60%
    crm.playbook_versions.create(
        playbook_id=playbook.id,
        version=2,
        prompt="challenger",
        is_active=False,
        is_challenger=True,
        success_count=1,
        failure_count=9,  # 10%
    )

    results = run_learning_cycle(crm)
    db.close()

    assert results[0].status == "retired_challenger"
    assert results[0].active_version == 1


def test_still_testing_when_within_margin(db_session_factory: sessionmaker) -> None:
    db = db_session_factory()
    crm = CRMService(db)
    playbook, _active = _seed_playbook(crm, success=5, failure=5)  # 50%
    crm.playbook_versions.create(
        playbook_id=playbook.id,
        version=2,
        prompt="challenger",
        is_active=False,
        is_challenger=True,
        success_count=5,
        failure_count=4,  # ~55.6%, within the 10% margin
    )

    results = run_learning_cycle(crm)
    db.close()

    assert results[0].status == "still_testing"


def test_gathering_challenger_data_below_min_samples(db_session_factory: sessionmaker) -> None:
    db = db_session_factory()
    crm = CRMService(db)
    playbook, _active = _seed_playbook(crm, success=6, failure=4)
    crm.playbook_versions.create(
        playbook_id=playbook.id,
        version=2,
        prompt="challenger",
        is_active=False,
        is_challenger=True,
        success_count=1,
        failure_count=1,  # only 2 outcomes so far
    )

    results = run_learning_cycle(crm)
    db.close()

    assert results[0].status == "gathering_challenger_data"


def test_digest_reports_activity_and_playbook_health(client: TestClient, db_session_factory: sessionmaker) -> None:
    company = client.post("/companies", json={"name": "Acme"}).json()
    contact = client.post("/contacts", json={"first_name": "Jane", "company_id": company["id"]}).json()
    client.post(
        "/deals",
        json={"title": "Acme deal", "value": 1000, "probability": 0.5, "contact_id": contact["id"]},
    )
    client.post("/agents/sales/plan")
    task = client.get("/tasks").json()[0]
    client.post(f"/tasks/{task['id']}/complete", json={"outcome": "won"})

    db = db_session_factory()
    crm = CRMService(db)
    summary = weekly_digest(crm)
    db.close()

    assert "sales" in summary
    assert "sales-follow-up" in summary
    assert "100%" in summary


def test_digest_handles_no_activity(db_session_factory: sessionmaker) -> None:
    db = db_session_factory()
    crm = CRMService(db)
    summary = weekly_digest(crm)
    db.close()

    assert "No tasks were completed" in summary


def test_learning_endpoints_over_http(client: TestClient) -> None:
    run_response = client.post("/learning/run")
    assert run_response.status_code == 200
    assert run_response.json() == []

    digest_response = client.get("/learning/digest")
    assert digest_response.status_code == 200
    assert "summary" in digest_response.json()
