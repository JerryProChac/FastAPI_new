from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.config import settings


def _fake_client(*, stop_reason: str = "tool_use", tool_input: dict | None = None) -> MagicMock:
    content = []
    if tool_input is not None:
        content = [SimpleNamespace(type="tool_use", input=tool_input)]
    response = SimpleNamespace(stop_reason=stop_reason, content=content)

    fake = MagicMock()
    fake.messages.create.return_value = response
    return fake


def _make_deal(client: TestClient) -> dict:
    company = client.post("/companies", json={"name": "Acme"}).json()
    contact = client.post(
        "/contacts", json={"first_name": "Sam", "company_id": company["id"]}
    ).json()
    return client.post(
        "/deals",
        json={"title": "Acme deal", "value": 1000, "probability": 0.5, "contact_id": contact["id"]},
    ).json()


def test_llm_path_is_skipped_without_an_api_key(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", None)
    with patch("app.command.llm_interpreter.anthropic.Anthropic") as mock_ctor:
        result = client.post("/command", json={"text": "what's on my plate"}).json()
    mock_ctor.assert_not_called()
    assert result["intent"] == "query"


def test_llm_path_routes_worklist_intent(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    fake = _fake_client(tool_input={"intent": "worklist"})
    with patch("app.command.llm_interpreter.anthropic.Anthropic", return_value=fake):
        result = client.post("/command", json={"text": "what should I focus on right now"}).json()

    fake.messages.create.assert_called_once()
    assert result["intent"] == "query"
    assert "empty" in result["reply"].lower()


def test_llm_path_routes_plan_intent(client: TestClient, monkeypatch) -> None:
    _make_deal(client)
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    fake = _fake_client(tool_input={"intent": "plan", "agent_name": "sales"})

    with patch("app.command.llm_interpreter.anthropic.Anthropic", return_value=fake):
        result = client.post("/command", json={"text": "get the sales team moving on open deals"}).json()

    assert result["intent"] == "plan"
    assert result["ok"] is True
    assert len(result["data"]) == 1


def test_llm_path_routes_approve_intent(client: TestClient, monkeypatch) -> None:
    _make_deal(client)
    plan = client.post("/agents/sales/plan").json()
    task_id = plan[0]["id"]

    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    fake = _fake_client(tool_input={"intent": "approve", "task_id": task_id})

    with patch("app.command.llm_interpreter.anthropic.Anthropic", return_value=fake):
        result = client.post("/command", json={"text": "go ahead and send that follow-up"}).json()

    assert result["intent"] == "command"
    assert result["ok"] is True
    assert client.get(f"/tasks/{task_id}").json()["status"] == "done"


def test_llm_path_routes_lookup_intent(client: TestClient, monkeypatch) -> None:
    _make_deal(client)
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    fake = _fake_client(tool_input={"intent": "lookup", "query": "Acme"})

    with patch("app.command.llm_interpreter.anthropic.Anthropic", return_value=fake):
        result = client.post("/command", json={"text": "pull up whatever we've got on Acme"}).json()

    assert result["intent"] == "query"
    assert "companies: Acme" in result["reply"]


def test_llm_failure_falls_back_to_rule_based_grammar(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    broken = MagicMock()
    broken.messages.create.side_effect = RuntimeError("network is down")

    with patch("app.command.llm_interpreter.anthropic.Anthropic", return_value=broken):
        result = client.post("/command", json={"text": "what's on my plate"}).json()

    assert result["ok"] is True
    assert "empty" in result["reply"].lower()


def test_llm_refusal_falls_back_to_rule_based_grammar(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    fake = _fake_client(stop_reason="refusal")

    with patch("app.command.llm_interpreter.anthropic.Anthropic", return_value=fake):
        result = client.post("/command", json={"text": "what's on my plate"}).json()

    assert result["ok"] is True
    assert "empty" in result["reply"].lower()


def test_llm_missing_tool_use_block_falls_back(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    fake = _fake_client(tool_input=None)  # no tool_use block at all

    with patch("app.command.llm_interpreter.anthropic.Anthropic", return_value=fake):
        result = client.post("/command", json={"text": "what's on my plate"}).json()

    assert result["ok"] is True
    assert "empty" in result["reply"].lower()
