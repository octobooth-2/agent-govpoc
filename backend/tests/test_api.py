from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool

from app.database import get_session
from app.main import app
from app.models import ToolUsage
from app.seed import seed


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        seed(session)

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    with TestClient(app, raise_server_exceptions=True) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def test_shadow_quarantine_and_audit(client: TestClient):
    shadow = next(a for a in client.get("/api/agents").json() if not a["registered"])
    agent_id = shadow["id"]
    assert client.get(f"/api/access/{agent_id}").json()["allowed"] is False
    assert (
        client.post(f"/api/agents/{agent_id}/status", json={"status": "quarantine"}).status_code
        == 403
    )
    response = client.post(
        f"/api/agents/{agent_id}/status",
        json={"status": "quarantine"},
        headers={"x-role": "security", "x-actor": "Seguran%C3%A7a"},
    )
    assert response.json()["status"] == "quarantine"
    assert client.get("/api/audit").json()[0]["actor"] == "Segurança"
    assert (
        client.post(
            f"/api/agents/{agent_id}/status",
            json={"status": "active"},
            headers={"x-role": "security"},
        ).status_code
        == 409
    )


def test_owner_and_lifecycle(client: TestClient):
    owner = {"x-role": "owner", "x-actor": "Ana Silva"}
    assert client.post("/api/agents/1/attest", headers=owner).status_code == 200
    assert client.post("/api/agents/2/attest", headers=owner).status_code == 403
    response = client.post(
        "/api/agents",
        headers=owner,
        json={"name": "Teste", "origin": "Custom", "owner": "Ana Silva"},
    )
    assert response.status_code == 201
    agent_id = response.json()["id"]
    assert (
        client.patch(f"/api/agents/{agent_id}", headers=owner, json={"name": "Novo"}).json()["name"]
        == "Novo"
    )
    assert (
        client.post(
            f"/api/agents/{agent_id}/status", headers=owner, json={"status": "active"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/agents/{agent_id}/status", headers=owner, json={"status": "approval"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/agents/{agent_id}/status",
            headers={"x-role": "security"},
            json={"status": "active"},
        ).status_code
        == 200
    )
    assert client.get(f"/api/access/{agent_id}").json()["allowed"] is True


def test_invalid_input_and_policy_data(client: TestClient):
    assert client.get("/api/agents", headers={"x-role": "root"}).status_code == 401
    assert (
        client.patch("/api/agents/1", headers={"x-role": "admin"}, json={"name": None}).status_code
        == 422
    )
    assert (
        client.post(
            "/api/agents",
            headers={"x-role": "admin"},
            json={"name": "Teste", "origin": "Custom", "owner": "Ana", "status": "active"},
        ).status_code
        == 400
    )
    assert client.get("/api/violations").json()
    assert client.get("/api/links").json()


def test_rename_keeps_graph_and_connectors_consistent(client: TestClient):
    headers = {"x-role": "admin"}
    response = client.patch("/api/agents/1", headers=headers, json={"name": "Novo nome"})
    assert response.status_code == 200
    assert any(link["source"] == "Novo nome" for link in client.get("/api/links").json())
    assert "Novo nome" in client.get("/api/connectors").json()[0]["agents"]
    assert (
        client.patch(
            "/api/agents/1", headers=headers, json={"name": "Analista financeiro"}
        ).status_code
        == 409
    )


def test_tokenomics_budgets_and_alerts(client: TestClient):
    rows = {row["agent_id"]: row for row in client.get("/api/tokenomics").json()}
    assert rows[1]["status"] == "normal"
    assert rows[2]["status"] == "atenção"
    assert rows[3]["status"] == "excedido"
    assert rows[1]["cost_per_million"] == 116
    path = "/api/agents/1/budgets/2026-11"
    assert client.put(path, json={"limit_usd": 14}).status_code == 403
    headers = {"x-role": "owner", "x-actor": "Ana Silva"}
    assert client.put(path, headers=headers, json={"limit_usd": 0}).status_code == 422
    assert (
        client.put(
            "/api/agents/1/budgets/2026-13", headers=headers, json={"limit_usd": 10}
        ).status_code
        == 422
    )
    assert client.put(path, headers=headers, json={"limit_usd": 14}).status_code == 200
    rows = {row["agent_id"]: row for row in client.get("/api/tokenomics").json()}
    assert rows[1]["status"] == "excedido"
    assert client.get("/api/audit").json()[0]["action"] == "orçamento"
    assert (
        client.put(
            "/api/agents/1/budgets/2026-12", headers=headers, json={"limit_usd": 20}
        ).status_code
        == 200
    )
    december = [row for row in client.get("/api/tokenomics").json() if row["period"] == "2026-12"]
    assert december[0]["tokens"] == 0
    assert december[0]["cost_per_million"] is None


def test_tool_usage_api(client: TestClient):
    response = client.get("/api/tool-usage")
    assert response.status_code == 200
    records = response.json()
    november = [item for item in records if item["period"] == "2026-11"]
    assert {item["tool"] for item in november} >= {"GitHub Copilot", "Claude Code", "ChatGPT"}
    assert sum(item["cost_usd"] for item in november) == 1623
    assert any(item["period"] == "2026-10" for item in records)


def test_openapi_docs_use_local_assets(client: TestClient):
    docs = client.get("/api/docs")
    assert docs.status_code == 200
    assert "/api/swagger-ui/swagger-ui-bundle.js" in docs.text
    assert "/api/swagger-ui-init.js" in docs.text
    assert client.get("/api/swagger-ui/swagger-ui-bundle.js").status_code == 200
    assert "/api/openapi.json" in client.get("/api/swagger-ui-init.js").text


def test_tool_usage_is_seeded_independently_for_existing_databases():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        seed(session)
        for item in session.exec(select(ToolUsage)).all():
            session.delete(item)
        session.commit()
        seed(session)
        seed(session)
        records = session.exec(select(ToolUsage)).all()
        assert len(records) == 8
        assert {item.tool for item in records} >= {"GitHub Copilot", "Claude Code", "ChatGPT"}
        assert all(item.tokens is None for item in records if item.billing_type == "licenças")
        assert all(item.seats is None for item in records if item.billing_type == "tokens")
    engine.dispose()
