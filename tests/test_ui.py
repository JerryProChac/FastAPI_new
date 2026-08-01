from fastapi.testclient import TestClient


def test_dashboard_serves_html(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Business AI Agent Ecosystem" in response.text


def test_dashboard_is_not_in_the_openapi_schema(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    assert "/" not in schema["paths"]
