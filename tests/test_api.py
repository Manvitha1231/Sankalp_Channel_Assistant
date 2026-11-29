from fastapi.testclient import TestClient
from app import app
import agent.graph as g
from agent.extraction import Extraction, ExtractedLine, grounded_model_lines
import pytest

client = TestClient(app)


def test_health_and_static():
    assert client.get("/api/health").json()["ok"]
    assert client.get("/").status_code == 200


def test_real_graph_api():
    response = client.post("/api/review", json={"task": "claims", "reference": "EML-017"})
    assert response.status_code == 200
    body = response.json()
    assert body["trace"] == [
        "validate_request",
        "parse_email",
        "resolve_and_check_claim",
        "compose_evidence_response",
    ]
    assert body["status"] == "policy_exception" and body["model_calls"] == 0
    assert (
        client.post("/api/ask", json={"question": "When does K2300101 expire?"}).json()["items"][0][
            "expiry_date"
        ]
        == "2025-09-30"
    )


def test_model_failure_falls_back(monkeypatch):
    monkeypatch.setattr(g, "model_configured", lambda: True)

    def broken(text):
        raise TimeoutError("provider timeout")

    monkeypatch.setattr(g, "extract_with_model", broken)
    body = client.post("/api/review", json={"reference": "EML-001", "use_model": True}).json()
    assert body["items"][0]["requested_value_inr"] == 5749.4
    assert body["model_calls"] == 1 and body["warnings"]


def test_model_success_and_omission(monkeypatch):
    monkeypatch.setattr(g, "model_configured", lambda: True)
    monkeypatch.setattr(g, "extract_with_model", lambda t: (g.extract_literal(t), {"total_tokens": 100}))
    r = client.post("/api/review", json={"reference": "EML-002", "use_model": True}).json()
    assert len(r["items"]) == 3 and r["token_usage"]["total_tokens"] == 100
    monkeypatch.setattr(g, "extract_with_model", lambda t: (g.extract_literal(t)[:1], {}))
    r = client.post("/api/review", json={"reference": "EML-002", "use_model": True}).json()
    assert len(r["items"]) == 3 and r["warnings"]


def test_unsupported_model_span():
    with pytest.raises(ValueError):
        grounded_model_lines(
            Extraction(lines=[ExtractedLine(source_text="invented batch K2300101 qty 99")]), "hello"
        )


def test_input_validation_and_sources():
    assert client.post("/api/review", json={"task": "execute"}).status_code == 422
    assert client.post("/api/review", json={"received_date": "tomorrow"}).status_code == 422
    assert client.post("/api/review", json={"text": "x" * 12001}).status_code == 422
    assert client.get("/api/source/primary_sales.csv/25051").json()["record"]["invoiced_qty"] == "231"
    assert client.get("/api/source/secret/1").status_code == 404
    assert client.get("/api/data/.env").status_code == 404
    assert client.post("/api/batch-review", json={"references": ["EML-001"] * 31}).status_code == 422


def test_branches_and_batch():
    assert client.post("/api/review", json={"task": "inventory"}).json()["metrics"]["zero_stock_skus"] == 23
    assert (
        client.post("/api/review", json={"task": "schemes", "quarter": "FY27Q2"}).json()["metrics"][
            "above_cap"
        ]
        is False
    )
    assert (
        len(client.post("/api/batch-review", json={"references": ["EML-001", "EML-027"]}).json()["results"])
        == 2
    )
