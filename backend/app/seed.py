from sqlmodel import Session, select

from app.models import (
    Agent,
    Budget,
    Connector,
    Incident,
    Link,
    Permission,
    Policy,
    Status,
    ToolUsage,
    Usage,
    Violation,
)


def key(record: Agent | Policy) -> int:
    assert record.id is not None
    return record.id


def seed(session: Session) -> None:
    if not session.exec(select(ToolUsage)).first():
        session.add_all(
            [
                ToolUsage(
                    tool="GitHub Copilot",
                    provider="GitHub",
                    period="2026-11",
                    billing_type="licenças",
                    seats=32,
                    cost_usd=608,
                ),
                ToolUsage(
                    tool="Claude Code",
                    provider="Anthropic",
                    period="2026-11",
                    billing_type="tokens",
                    tokens=3_200_000,
                    cost_usd=92,
                ),
                ToolUsage(
                    tool="ChatGPT",
                    provider="OpenAI",
                    period="2026-11",
                    billing_type="licenças",
                    seats=20,
                    cost_usd=400,
                ),
                ToolUsage(
                    tool="OpenAI API",
                    provider="OpenAI",
                    period="2026-11",
                    billing_type="tokens",
                    tokens=5_400_000,
                    cost_usd=135,
                ),
                ToolUsage(
                    tool="Gemini Code Assist",
                    provider="Google",
                    period="2026-11",
                    billing_type="licenças",
                    seats=12,
                    cost_usd=228,
                ),
                ToolUsage(
                    tool="Cursor",
                    provider="Anysphere",
                    period="2026-11",
                    billing_type="licenças",
                    seats=8,
                    cost_usd=160,
                ),
                ToolUsage(
                    tool="GitHub Copilot",
                    provider="GitHub",
                    period="2026-10",
                    billing_type="licenças",
                    seats=28,
                    cost_usd=532,
                ),
                ToolUsage(
                    tool="Claude Code",
                    provider="Anthropic",
                    period="2026-10",
                    billing_type="tokens",
                    tokens=2_100_000,
                    cost_usd=68,
                ),
            ]
        )
    if session.exec(select(Agent)).first():
        session.commit()
        return
    agents = [
        Agent(
            agent_id="AG-001",
            name="Assistente de compras",
            origin="Copilot Studio",
            owner="Ana Silva",
            status=Status.ACTIVE,
            risk_score=28,
            description="Auxilia a equipe de compras com consultas internas.",
            model_card="Modelo fictício: GPT; dados internos; revisão humana para compras.",
        ),
        Agent(
            agent_id="AG-002",
            name="Analista financeiro",
            origin="Foundry",
            owner="Bruno Lima",
            status=Status.ACTIVE,
            risk_score=72,
            risk_classification="alto",
            model_card="Modelo fictício: LLM; análises financeiras.",
        ),
        Agent(
            agent_id="AG-003",
            name="Bot desconhecido",
            origin="Terceiros",
            owner="Não identificado",
            status=Status.ACTIVE,
            registered=False,
            risk_score=95,
            risk_classification="alto",
            description="Agente shadow descoberto no tráfego simulado.",
        ),
        Agent(
            agent_id="AG-004",
            name="Resumo de chamados",
            origin="Custom",
            owner="Carla Souza",
            status=Status.DRAFT,
            risk_score=18,
            model_card="Modelo fictício: LLM; resume chamados sem dados pessoais.",
        ),
    ]
    policies = [
        Policy(name="Sem PII", description="Não enviar dados pessoais a modelos externos."),
        Policy(
            name="Sem acesso externo", description="Bloquear conexões externas não autorizadas."
        ),
        Policy(name="Human-in-the-loop", description="Exigir aprovação humana em ações sensíveis."),
    ]
    session.add_all(agents)
    session.add_all(policies)
    session.flush()
    session.add_all(
        [
            Violation(
                agent_id=key(agents[2]),
                policy_id=key(policies[1]),
                detail="Conexão externa não autorizada detectada.",
                severity="crítica",
            ),
            Violation(
                agent_id=key(agents[1]),
                policy_id=key(policies[0]),
                detail="Possível dado pessoal em prompt fictício.",
                severity="alta",
            ),
            Permission(
                agent_id=key(agents[0]),
                resource="Catálogo de compras",
                scope="read",
                role="leitor",
                condition="risco < 80",
            ),
            Permission(
                agent_id=key(agents[1]),
                resource="Relatórios financeiros",
                scope="read",
                role="analista",
                condition="risco < 80",
            ),
            Permission(
                agent_id=key(agents[2]),
                resource="API externa",
                scope="write",
                role="desconhecido",
                condition="risco < 80",
            ),
            Link(
                source="Ana Silva",
                target="Assistente de compras",
                kind="usuário",
                agent_id=agents[0].id,
            ),
            Link(
                source="Assistente de compras",
                target="Catálogo de compras",
                kind="recurso",
                agent_id=agents[0].id,
            ),
            Link(
                source="Analista financeiro",
                target="Relatórios financeiros",
                kind="recurso",
                agent_id=agents[1].id,
            ),
            Link(
                source="Bot desconhecido",
                target="API externa",
                kind="recurso",
                agent_id=agents[2].id,
            ),
            Link(
                source="Assistente de compras",
                target="Analista financeiro",
                kind="agente",
                agent_id=agents[0].id,
            ),
            Connector(
                name="Serviço de ferramentas",
                protocol="MCP",
                agents="Assistente de compras, Analista financeiro",
                description="Catálogo fictício de ferramentas.",
            ),
            Connector(
                name="Troca entre agentes",
                protocol="A2A",
                agents="Assistente de compras, Analista financeiro",
                description="Comunicação simulada entre agentes.",
            ),
            Incident(
                agent_id=key(agents[2]),
                title="Conexão externa suspeita",
                severity="crítica",
                status="aberto",
            ),
            Usage(agent_id=key(agents[0]), period="2026-11", tokens=125000, cost_usd=14.5),
            Usage(agent_id=key(agents[1]), period="2026-11", tokens=83000, cost_usd=9.8),
            Usage(agent_id=key(agents[2]), period="2026-11", tokens=32000, cost_usd=4.2),
            Budget(agent_id=key(agents[0]), period="2026-11", limit_usd=20),
            Budget(agent_id=key(agents[1]), period="2026-11", limit_usd=10),
            Budget(agent_id=key(agents[2]), period="2026-11", limit_usd=3),
        ]
    )
    session.commit()
