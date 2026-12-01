# AgentGov

POC independente para consolidar dados de governança como os apresentados pelo
[Microsoft Agent 365](https://learn.microsoft.com/en-us/microsoft-agent-365/overview),
incluindo inventário, responsáveis, permissões, uso e sinais de risco. Não é uma cópia
da interface do produto. Todos os agentes, pessoas, eventos, conectores, custos e
classificações são fictícios. Não há integração com Microsoft Agent 365 nem avaliação
real de conformidade com EU AI Act ou ISO 42001.

O AgentGov tem identidade e experiência próprias. Nesta POC, inventário, donos, uso,
permissões e riscos são exemplos dos **tipos de dados** que se pretende reunir, não
reprodução de telas ou confirmação de paridade de funcionalidades com o Agent 365.
Tokenomics multifornnecedor, políticas, orçamentos e alertas são recursos próprios
da POC; seus dados também são simulados e não vêm do Agent 365.

> **Não use em produção ou com dados reais.** A identidade é simulada por cabeçalhos que
> qualquer pessoa pode alterar; não há autenticação real. Políticas, incidentes, relações,
> consumo e detecções são exemplos pré-carregados, não coletores ou mecanismos de proteção
> conectados a sistemas reais. O log é append-only pela API, mas SQLite não é imutável.

## Executar com Docker

Requisitos: Docker e plugin Docker Compose.

```bash
docker compose up --build -d
```

Abra <http://localhost:8080>; documentação OpenAPI em
<http://localhost:8080/api/docs>. O volume `agentgov-data` persiste o SQLite. Para encerrar:
`docker compose down`. Para reiniciar os dados fictícios, execute `docker compose down -v`
(isso apaga o volume de dados deste projeto).

## Desenvolvimento local

Requisitos: Python 3.12, [uv](https://docs.astral.sh/uv/), Node.js 22.12+ e npm.

```bash
cd backend
uv sync --frozen
uv run uvicorn app.main:app --reload
```

Em outro terminal:

```bash
cd frontend
npm ci
npm run dev
```

Abra o endereço exibido pelo Vite. O proxy de desenvolvimento encaminha `/api` à porta 8000.
O banco local `backend/agentgov.db` é criado e populado na primeira inicialização.

Para validar:

```bash
cd backend
uv run ruff check . && uv run ruff format --check . && uv run mypy app tests && uv run pytest -q
cd ../frontend
npm run lint && npm test && npm run build
```

## Arquitetura e capacidades

O frontend React/Vite usa TanStack Query, React Router, React Flow, Recharts e Tailwind.
O backend FastAPI/SQLModel fornece uma API REST com SQLite. O seed é carregado apenas quando
o inventário está vazio. O fluxo de vida permite rascunho → aprovação → ativo, quarentena
e aposentadoria; a quarentena exige papel admin ou segurança e a ativação exige aprovação
por esses papéis. Agentes aposentados com registros associados permanecem no inventário
para preservar o histórico. O dono pode atestar e editar seus agentes.

O controle de acesso exibe escopos e condições fictícias: `/api/access/{id}` simula bloqueio
quando o agente não está ativo ou seu risco é ≥ 80. As violações e a comunicação MCP/A2A
são dados de demonstração; não interceptam solicitações nem executam protocolos. A tela
de segurança exibe incidentes, risco e model cards ilustrativos; auditoria registra alterações.
O módulo **Tokenomics** agrega tokens e custo por agente e mês, calcula custo por milhão
de tokens, permite definir orçamentos mensais em dólares e sinaliza 80% e 100% do limite.
Os alertas são informativos: não há medição real nem bloqueio automático do consumo.
Também exibe uma visão fictícia de custos de GitHub Copilot, Claude Code, ChatGPT,
OpenAI API, Gemini Code Assist e Cursor, por mês e modalidade de cobrança. Licenças são
quantidades atribuídas, não usuários únicos; os tokens exibidos são parciais, pois não
há dados de tokens nas fontes de licença. Os valores não representam preços reais e não
existe conexão com as ferramentas. Custos de ferramentas e de agentes são visões
independentes, sem total consolidado, para evitar dupla contagem.
O dashboard permite trocar entre TI, Segurança e Negócio.

Para simular papéis, use o seletor no cabeçalho: `admin`, `security`, `owner` ou `viewer`.
Em `owner`, informe exatamente o nome do dono, por exemplo `Ana Silva`. Para chamadas diretas,
envie `X-Role` e `X-Actor` (ator codificado como URI para caracteres não ASCII).
Esses cabeçalhos são apenas uma simulação de RBAC/ABAC, não um mecanismo de segurança.

## Roteiro da demonstração

1. Em **Inventário**, identifique o **Bot desconhecido** com selo *Shadow agent*. Com o papel
   **Segurança**, clique em **Quarentenar**. A ação atualiza o status e aparece em **Auditoria**;
   em **Acessos**, o agente permanece bloqueado.
2. Em **Políticas**, veja a violação de acesso externo. Em **Mapa de relações**, o agente e
   sua conexão aparecem em vermelho. Os dados permanecem visíveis após a quarentena.
3. Para demonstrar o bloqueio do pipeline, crie um PR de teste descartável e adicione, sem
   executá-lo, o seguinte arquivo `backend/app/demo_insegura.py`:

   ```python
   import subprocess

   command = "echo demo"
   subprocess.Popen(command, shell=True)
   ```

   A regra Bandit B602 deve identificar o uso de shell com comando dinâmico como alta severidade
   e falhar o check **SAST / Bandit e Semgrep**. Remova o arquivo antes de finalizar o PR;
   nunca faça merge do exemplo inseguro. A aprovação do ruleset depende de configurar os
   checks obrigatórios no GitHub.
4. Em **Tokenomics**, selecione novembro de 2026 para ver consumo, custo unitário e agentes
   próximos ou acima do orçamento. Como **Admin**, altere um orçamento e observe o alerta e
   a nova entrada na auditoria. Na mesma tela, veja o custo fictício por ferramenta e altere
   o período para outubro de 2026.

## Esteira e checks obrigatórios

Os workflows rodam em PRs e em pushes para `main`; revisão de dependências é específica de PR.
Depois que os workflows executarem ao menos uma vez, configure no ruleset da `main` os nomes
exatos dos checks:

- `Backend / ruff, mypy e pytest`
- `Frontend / eslint, tipos, testes e build`
- `CodeQL / python`
- `CodeQL / javascript-typescript`
- `SAST / Bandit e Semgrep`
- `SCA / revisão de dependências`
- `SCA / pip-audit e npm audit`
- `Secrets / Gitleaks`
- `Container e IaC / Trivy e Hadolint`
- `Supply chain / SBOM e licenças`
- `DAST / OWASP ZAP baseline`

CodeQL usa configuração avançada e publica SARIF; resultados com CVSS ≥ 7 falham o check.
Bandit bloqueia severidade alta, Semgrep bloqueia regras `ERROR`, dependency review e npm audit
bloqueiam high/critical; pip-audit bloqueia vulnerabilidades conhecidas. Trivy publica SARIF
e bloqueia high/critical no filesystem e nas imagens; Hadolint bloqueia erros. O ZAP baseline
é conservador e também pode falhar por avisos de menor gravidade. O SBOM CycloneDX é publicado
como artefato e há verificação de licenças. A disponibilidade de SARIF e revisão de dependências
depende das permissões e recursos do GitHub; falhas de infraestrutura não são ignoradas.
O ZAP classifica a detecção de aplicação SPA como informativa, sem desabilitar as regras de
vulnerabilidade; o alerta informativo sobre cache é esperado para o conteúdo público da POC.
O CodeQL default setup não deve ser habilitado junto ao workflow avançado.

Dependabot cobre pip, npm, GitHub Actions e as duas imagens Docker. Consulte `SECURITY.md`
para reporte de vulnerabilidades.
