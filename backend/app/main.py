from contextlib import asynccontextmanager
from typing import Annotated
from urllib.parse import unquote
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Path, Response, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select
from swagger_ui_bundle import swagger_ui_path  # type: ignore[import-untyped]

from app.database import engine, get_session, init_db
from app.models import (
    Agent,
    AgentCreate,
    AgentUpdate,
    Audit,
    Budget,
    BudgetInput,
    Connector,
    Incident,
    Link,
    Permission,
    Policy,
    Status,
    StatusChange,
    ToolUsage,
    Usage,
    Violation,
    now,
)
from app.seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with Session(engine) as session:
        seed(session)
    yield


app = FastAPI(
    title="AgentGov API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None,
    openapi_url="/api/openapi.json",
)
app.mount("/api/swagger-ui", StaticFiles(directory=swagger_ui_path), name="swagger-ui")
DB = Annotated[Session, Depends(get_session)]


@app.get("/api/docs", include_in_schema=False, response_class=HTMLResponse)
def docs() -> str:
    return """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>AgentGov API - Swagger UI</title>
<link rel="stylesheet" href="/api/swagger-ui/swagger-ui.css"></head>
<body><div id="swagger-ui"></div>
<script src="/api/swagger-ui/swagger-ui-bundle.js"></script>
<script src="/api/swagger-ui-init.js"></script></body></html>"""


@app.get("/api/swagger-ui-init.js", include_in_schema=False)
def docs_init() -> Response:
    return Response(
        "window.ui = SwaggerUIBundle({url: '/api/openapi.json', dom_id: '#swagger-ui'});",
        media_type="application/javascript",
    )


class Identity:
    def __init__(self, role: str, actor: str):
        self.role = role
        self.actor = actor


def identity(
    x_role: Annotated[str, Header()] = "viewer",
    x_actor: Annotated[str, Header()] = "Visitante",
) -> Identity:
    if x_role not in {"admin", "security", "owner", "viewer"}:
        raise HTTPException(status_code=401, detail="Papel fictício inválido")
    x_actor = unquote(x_actor)
    if not x_actor.strip():
        raise HTTPException(status_code=400, detail="Informe o ator fictício")
    return Identity(x_role, x_actor)


User = Annotated[Identity, Depends(identity)]


def require(user: Identity, *roles: str) -> None:
    if user.role not in roles:
        raise HTTPException(status_code=403, detail="Papel sem permissão para esta ação")


def agent_or_404(session: Session, agent_id: int) -> Agent:
    agent = session.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agente não encontrado")
    return agent


def require_owner(user: Identity, agent: Agent) -> None:
    require(user, "admin", "owner")
    if user.role == "owner" and user.actor != agent.owner:
        raise HTTPException(status_code=403, detail="Ação permitida apenas ao dono")


def audit(session: Session, user: Identity, action: str, agent: Agent, detail: str) -> None:
    assert agent.id is not None
    session.add(Audit(actor=user.actor, action=action, agent_id=agent.id, detail=detail))


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/agents", response_model=list[Agent])
def agents(session: DB, user: User):
    return session.exec(select(Agent).order_by(Agent.id)).all()  # type: ignore[arg-type]


@app.get("/api/agents/{agent_id}", response_model=Agent)
def get_agent(agent_id: int, session: DB, user: User):
    return agent_or_404(session, agent_id)


@app.post("/api/agents", response_model=Agent, status_code=201)
def create_agent(data: AgentCreate, session: DB, user: User):
    require(user, "admin", "owner")
    if user.role == "owner" and data.owner != user.actor:
        raise HTTPException(status_code=403, detail="O dono deve ser o ator atual")
    if data.status != Status.DRAFT:
        raise HTTPException(status_code=400, detail="Novos agentes devem começar em rascunho")
    if session.exec(select(Agent).where(Agent.name == data.name)).first():
        raise HTTPException(status_code=409, detail="Já existe um agente com este nome")
    agent = Agent.model_validate(data, update={"agent_id": f"AG-{uuid4().hex[:12].upper()}"})
    session.add(agent)
    session.flush()
    audit(session, user, "criação", agent, "Agente criado")
    session.commit()
    session.refresh(agent)
    return agent


@app.patch("/api/agents/{agent_id}", response_model=Agent)
def update_agent(agent_id: int, data: AgentUpdate, session: DB, user: User):
    agent = agent_or_404(session, agent_id)
    require_owner(user, agent)
    changes = data.model_dump(exclude_unset=True)
    if any(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail="Campos não podem ser nulos")
    if user.role == "owner" and "owner" in changes and changes["owner"] != user.actor:
        raise HTTPException(
            status_code=403, detail="Somente administradores podem transferir a posse"
        )
    new_name = changes.get("name")
    if new_name and new_name != agent.name:
        if session.exec(select(Agent).where(Agent.name == new_name)).first():
            raise HTTPException(status_code=409, detail="Já existe um agente com este nome")
        for link in session.exec(select(Link)).all():
            if link.source == agent.name:
                link.source = new_name
            if link.target == agent.name:
                link.target = new_name
            session.add(link)
        for connector in session.exec(select(Connector)).all():
            names = connector.agents.split(", ")
            connector.agents = ", ".join(new_name if name == agent.name else name for name in names)
            session.add(connector)
    agent.sqlmodel_update(changes)
    audit(session, user, "edição", agent, ", ".join(changes))
    session.add(agent)
    session.commit()
    session.refresh(agent)
    return agent


TRANSITIONS = {
    Status.DRAFT: {Status.APPROVAL, Status.QUARANTINE, Status.RETIRED},
    Status.APPROVAL: {Status.DRAFT, Status.ACTIVE, Status.QUARANTINE, Status.RETIRED},
    Status.ACTIVE: {Status.QUARANTINE, Status.RETIRED},
    Status.QUARANTINE: {Status.APPROVAL, Status.RETIRED},
    Status.RETIRED: set(),
}


@app.post("/api/agents/{agent_id}/status", response_model=Agent)
def change_status(agent_id: int, data: StatusChange, session: DB, user: User):
    agent = agent_or_404(session, agent_id)
    if data.status == Status.QUARANTINE or data.status == Status.ACTIVE:
        require(user, "admin", "security")
    else:
        require_owner(user, agent)
    if data.status not in TRANSITIONS[agent.status]:
        raise HTTPException(status_code=409, detail="Transição de ciclo de vida inválida")
    previous = agent.status
    agent.status = data.status
    audit(session, user, "ciclo de vida", agent, f"{previous} → {data.status}")
    session.add(agent)
    session.commit()
    session.refresh(agent)
    return agent


@app.post("/api/agents/{agent_id}/attest", response_model=Agent)
def attest(agent_id: int, session: DB, user: User):
    agent = agent_or_404(session, agent_id)
    require_owner(user, agent)
    if agent.status == Status.RETIRED:
        raise HTTPException(status_code=409, detail="Agente aposentado não pode ser atestado")
    agent.attested_at = now()
    audit(session, user, "atestação", agent, "Dono confirmou a revisão")
    session.add(agent)
    session.commit()
    session.refresh(agent)
    return agent


@app.delete("/api/agents/{agent_id}", status_code=204)
def delete_agent(agent_id: int, session: DB, user: User):
    require(user, "admin")
    agent = agent_or_404(session, agent_id)
    if agent.status != Status.RETIRED:
        raise HTTPException(status_code=409, detail="Aposente o agente antes da exclusão")
    if any(
        session.exec(select(model).where(model.agent_id == agent_id)).first()
        for model in (Permission, Violation, Incident, Usage, Link, Budget)
    ):
        raise HTTPException(
            status_code=409, detail="Agente possui registros associados; mantenha-o aposentado"
        )
    audit(session, user, "exclusão", agent, agent.name)
    session.delete(agent)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/api/policies", response_model=list[Policy])
def policies(session: DB, user: User):
    return session.exec(select(Policy)).all()


@app.get("/api/violations", response_model=list[Violation])
def violations(session: DB, user: User):
    return session.exec(select(Violation)).all()


@app.get("/api/permissions", response_model=list[Permission])
def permissions(session: DB, user: User):
    return session.exec(select(Permission)).all()


@app.get("/api/access/{agent_id}")
def access(agent_id: int, session: DB, user: User):
    agent = agent_or_404(session, agent_id)
    allowed = agent.status == Status.ACTIVE and agent.risk_score < 80
    return {
        "allowed": allowed,
        "reason": "Permitido" if allowed else "Bloqueado por status ou risco",
    }


@app.get("/api/links", response_model=list[Link])
def links(session: DB, user: User):
    return session.exec(select(Link)).all()


@app.get("/api/connectors", response_model=list[Connector])
def connectors(session: DB, user: User):
    return session.exec(select(Connector)).all()


@app.get("/api/incidents", response_model=list[Incident])
def incidents(session: DB, user: User):
    return session.exec(select(Incident)).all()


@app.get("/api/usage", response_model=list[Usage])
def usage(session: DB, user: User):
    return session.exec(select(Usage)).all()


@app.get("/api/tool-usage", response_model=list[ToolUsage])
def tool_usage(session: DB, user: User):
    return session.exec(select(ToolUsage)).all()


@app.get("/api/tokenomics")
def tokenomics(session: DB, user: User):
    usage_records = session.exec(select(Usage)).all()
    budgets = session.exec(select(Budget)).all()
    keys = {(item.agent_id, item.period) for item in usage_records}
    keys.update((item.agent_id, item.period) for item in budgets)
    result = []
    for agent_id, period in sorted(keys):
        matching = [
            item for item in usage_records if item.agent_id == agent_id and item.period == period
        ]
        tokens = sum(item.tokens for item in matching)
        cost = round(sum(item.cost_usd for item in matching), 2)
        budget = next(
            (
                item.limit_usd
                for item in budgets
                if item.agent_id == agent_id and item.period == period
            ),
            None,
        )
        percent = round(cost / budget * 100, 1) if budget is not None else None
        budget_status = (
            "sem orçamento"
            if percent is None
            else "excedido"
            if percent >= 100
            else "atenção"
            if percent >= 80
            else "normal"
        )
        result.append(
            {
                "agent_id": agent_id,
                "period": period,
                "tokens": tokens,
                "cost_usd": cost,
                "budget_usd": budget,
                "percent": percent,
                "status": budget_status,
                "cost_per_million": round(cost * 1_000_000 / tokens, 2) if tokens else None,
            }
        )
    return result


@app.put("/api/agents/{agent_id}/budgets/{period}", response_model=Budget)
def set_budget(
    agent_id: int,
    period: Annotated[str, Path(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")],
    data: BudgetInput,
    session: DB,
    user: User,
):
    agent = agent_or_404(session, agent_id)
    require_owner(user, agent)
    budget = session.exec(
        select(Budget).where(Budget.agent_id == agent_id, Budget.period == period)
    ).first()
    if budget is None:
        budget = Budget(agent_id=agent_id, period=period, limit_usd=data.limit_usd)
    else:
        budget.limit_usd = data.limit_usd
    session.add(budget)
    audit(session, user, "orçamento", agent, f"{period}: US$ {data.limit_usd:.2f}")
    session.commit()
    session.refresh(budget)
    return budget


@app.get("/api/audit", response_model=list[Audit])
def audit_log(session: DB, user: User):
    return session.exec(select(Audit).order_by(Audit.id.desc())).all()  # type: ignore[union-attr]
