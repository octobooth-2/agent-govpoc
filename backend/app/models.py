from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


def now() -> datetime:
    return datetime.now(UTC)


class Status(StrEnum):
    DRAFT = "draft"
    APPROVAL = "approval"
    ACTIVE = "active"
    QUARANTINE = "quarantine"
    RETIRED = "retired"


class AgentBase(SQLModel):
    name: str = Field(min_length=1, max_length=100)
    origin: str = Field(min_length=1, max_length=100)
    owner: str = Field(min_length=1, max_length=100)
    version: str = Field(default="1.0", max_length=30)
    description: str = Field(default="", max_length=1000)
    status: Status = Status.DRAFT
    registered: bool = True
    risk_score: int = Field(default=0, ge=0, le=100)
    risk_classification: str = "limitado"
    model_card: str = ""
    attested_at: datetime | None = None


class Agent(AgentBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    agent_id: str = Field(index=True, unique=True)


class AgentCreate(AgentBase):
    pass


class AgentUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    origin: str | None = Field(default=None, min_length=1, max_length=100)
    owner: str | None = Field(default=None, min_length=1, max_length=100)
    version: str | None = Field(default=None, max_length=30)
    description: str | None = Field(default=None, max_length=1000)
    risk_score: int | None = Field(default=None, ge=0, le=100)
    risk_classification: str | None = None
    model_card: str | None = None


class StatusChange(SQLModel):
    status: Status


class Policy(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    description: str


class Violation(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    agent_id: int = Field(foreign_key="agent.id", index=True)
    policy_id: int = Field(foreign_key="policy.id")
    detail: str
    severity: str


class Permission(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    agent_id: int = Field(foreign_key="agent.id", index=True)
    resource: str
    scope: str
    role: str
    condition: str


class Link(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    source: str
    target: str
    kind: str
    agent_id: int | None = Field(default=None, foreign_key="agent.id")


class Connector(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    protocol: str
    agents: str
    description: str


class Incident(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    agent_id: int = Field(foreign_key="agent.id")
    title: str
    severity: str
    status: str


class Usage(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    agent_id: int = Field(foreign_key="agent.id")
    period: str
    tokens: int
    cost_usd: float


class ToolUsage(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    tool: str
    provider: str
    period: str
    billing_type: str
    seats: int | None = None
    tokens: int | None = None
    cost_usd: float


class Budget(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("agent_id", "period"),)
    id: int | None = Field(default=None, primary_key=True)
    agent_id: int = Field(foreign_key="agent.id", index=True)
    period: str = Field(regex=r"^\d{4}-(0[1-9]|1[0-2])$")
    limit_usd: float = Field(gt=0, le=1_000_000)


class BudgetInput(SQLModel):
    limit_usd: float = Field(gt=0, le=1_000_000)


class Audit(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    timestamp: datetime = Field(default_factory=now)
    actor: str
    action: str
    agent_id: int
    detail: str
