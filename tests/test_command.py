from fastapi.testclient import TestClient


def _say(client: TestClient, text: str) -> dict:
    response = client.post("/command", json={"text": text})
    assert response.status_code == 200
    return response.json()


def _make_deal(client: TestClient, *, company_name: str = "Acme Corp") -> dict:
    company = client.post("/companies", json={"name": company_name}).json()
    contact = client.post(
        "/contacts", json={"first_name": "Jane", "last_name": "Doe", "company_id": company["id"]}
    ).json()
    deal = client.post(
        "/deals",
        json={
            "title": f"{company_name} renewal",
            "value": 5000,
            "probability": 0.5,
            "contact_id": contact["id"],
            "company_id": company["id"],
        },
    ).json()
    return deal


def test_worklist_query_when_empty(client: TestClient) -> None:
    result = _say(client, "what's on my plate today?")
    assert result["intent"] == "query"
    assert result["ok"] is True
    assert "empty" in result["reply"].lower()
    assert result["data"] == []


def test_unknown_command_returns_help(client: TestClient) -> None:
    result = _say(client, "book me a flight to mars")
    assert result["intent"] == "unknown"
    assert result["ok"] is False
    assert "didn't catch" in result["reply"]


def test_plan_via_text_command(client: TestClient) -> None:
    _make_deal(client)

    result = _say(client, "run the sales plan")
    assert result["intent"] == "plan"
    assert result["ok"] is True
    assert "sales" in result["reply"]
    assert len(result["data"]) == 1

    worklist = _say(client, "what's on my plate")
    assert len(worklist["data"]) == 1


def test_approve_via_text_command(client: TestClient) -> None:
    _make_deal(client)
    plan_result = _say(client, "run the sales plan")
    task_id = plan_result["data"][0]

    result = _say(client, f"approve task {task_id}")
    assert result["intent"] == "command"
    assert result["ok"] is True
    assert result["reply"].startswith("Done")

    task = client.get(f"/tasks/{task_id}").json()
    assert task["status"] == "done"


def test_approve_unknown_task_id(client: TestClient) -> None:
    fake_id = "00000000-0000-0000-0000-000000000000"
    result = _say(client, f"approve task {fake_id}")
    assert result["ok"] is False
    assert "couldn't find" in result["reply"]


def test_lookup_by_name(client: TestClient) -> None:
    _make_deal(client, company_name="Acme Corp")

    result = _say(client, "how's Acme Corp doing?")
    assert result["intent"] == "query"
    assert result["ok"] is True
    assert "companies: Acme Corp" in result["reply"]
    assert "deals:" in result["reply"]

    empty = _say(client, "status of Wayne Enterprises")
    assert empty["data"] == []
