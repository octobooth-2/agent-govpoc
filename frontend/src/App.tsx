import { useState, type FormEvent } from 'react'
import { NavLink, Route, Routes } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Background, Controls, ReactFlow, type Edge, type Node } from '@xyflow/react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { request, statusLabels, type Agent, type Audit, type Connector, type Identity, type Incident, type Link, type Permission, type Policy, type Status, type Tokenomics, type ToolUsage, type Usage, type Violation } from './api'
import { summarizeTools } from './tokenomics'

const navigation = [
  ['/', 'Visão geral'], ['/registry', 'Inventário'], ['/access', 'Acessos'],
  ['/policies', 'Políticas'], ['/graph', 'Mapa de relações'], ['/security', 'Segurança'],
  ['/interop', 'Interoperabilidade'], ['/tokenomics', 'Tokenomics'], ['/audit', 'Auditoria'],
]

function useData<T>(path: string, identity: Identity) {
  return useQuery({ queryKey: [path, identity], queryFn: () => request<T>(path, identity) })
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="panel"><h2>{title}</h2>{children}</section>
}

function ErrorMessage({ error }: { error: Error | null }) {
  return error ? <p role="alert" className="error">{error.message}</p> : null
}

function Dashboard({ agents, violations, incidents, usage }: { agents: Agent[]; violations: Violation[]; incidents: Incident[]; usage: Usage[] }) {
  const [persona, setPersona] = useState('TI')
  const metrics = persona === 'TI'
    ? [['Agentes', agents.length], ['Shadow agents', agents.filter(a => !a.registered).length], ['Em quarentena', agents.filter(a => a.status === 'quarantine').length]]
    : persona === 'Segurança'
      ? [['Violações', violations.length], ['Incidentes', incidents.length], ['Risco alto (≥ 80)', agents.filter(a => a.risk_score >= 80).length]]
      : [['Agentes ativos', agents.filter(a => a.status === 'active').length], ['Tokens', usage.reduce((n, u) => n + u.tokens, 0).toLocaleString('pt-BR')], ['Custo (US$)', usage.reduce((n, u) => n + u.cost_usd, 0).toFixed(2)]]
  return <><div className="toolbar"><div><h1>Governança em um só lugar</h1><p>Visibilidade, controle e confiança para agentes de IA.</p></div><label>Persona <select value={persona} onChange={e => setPersona(e.target.value)}><option>TI</option><option>Segurança</option><option>Negócio</option></select></label></div>
    <div className="metrics">{metrics.map(([label, value]) => <div className="metric" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
    <Panel title="Risco por agente"><div className="chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={agents} margin={{ bottom: 20 }}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="name" tick={{ fontSize: 11 }} /><YAxis domain={[0, 100]} /><Tooltip /><Bar dataKey="risk_score" name="Risco" fill="#6d5dfc" /></BarChart></ResponsiveContainer></div></Panel>
  </>
}

function Registry({ agents, identity }: { agents: Agent[]; identity: Identity }) {
  const client = useQueryClient()
  const [name, setName] = useState('')
  const [owner, setOwner] = useState('')
  const [origin, setOrigin] = useState('Custom')
  const [editing, setEditing] = useState<number | null>(null)
  const [editName, setEditName] = useState('')
  const mutation = useMutation({
    mutationFn: ({ path, method, body }: { path: string; method: string; body?: object }) => request(path, identity, { method, body: body ? JSON.stringify(body) : undefined }),
    onSuccess: () => { void client.invalidateQueries(); setName(''); setOwner(''); setEditing(null) },
  })
  function create(e: FormEvent) {
    e.preventDefault()
    mutation.mutate({ path: '/agents', method: 'POST', body: { name, owner, origin } })
  }
  function transition(agent: Agent, status: Status) {
    mutation.mutate({ path: `/agents/${agent.id}/status`, method: 'POST', body: { status } })
  }
  return <><h1>Inventário de agentes</h1><p>Registre, revise e controle o ciclo de vida dos agentes.</p><ErrorMessage error={mutation.error} />
    <Panel title="Cadastrar agente"><form className="inline-form" onSubmit={create}><input aria-label="Nome do agente" placeholder="Nome do agente" value={name} onChange={e => setName(e.target.value)} required /><input aria-label="Dono" placeholder="Dono" value={owner} onChange={e => setOwner(e.target.value)} required /><select aria-label="Origem" value={origin} onChange={e => setOrigin(e.target.value)}><option>Custom</option><option>Copilot Studio</option><option>Foundry</option><option>Terceiros</option></select><button disabled={mutation.isPending}>Cadastrar</button></form></Panel>
    <div className="cards">{agents.map(a => <article className="panel agent" key={a.id}><div className="toolbar"><div><span className="eyebrow">{a.agent_id} · {a.origin}</span><h2>{a.name}</h2></div><span className={`badge ${a.status}`}>{statusLabels[a.status]}</span></div>
      {!a.registered && <span className="badge shadow">Shadow agent</span>}<p>{a.description || 'Sem descrição.'}</p><p><strong>Dono:</strong> {a.owner} · v{a.version} · <strong>Risco:</strong> {a.risk_score}/100</p><p><strong>Atestação:</strong> {a.attested_at ? new Date(a.attested_at).toLocaleDateString('pt-BR') : 'Pendente'}</p>
      {editing === a.id && <form className="inline-form" onSubmit={e => { e.preventDefault(); mutation.mutate({ path: `/agents/${a.id}`, method: 'PATCH', body: { name: editName } }) }}><input aria-label="Novo nome" value={editName} onChange={e => setEditName(e.target.value)} required /><button>Salvar</button><button type="button" className="secondary" onClick={() => setEditing(null)}>Cancelar</button></form>}
      <div className="actions"><button className="secondary" onClick={() => { setEditing(a.id); setEditName(a.name) }}>Editar</button><button className="secondary" onClick={() => mutation.mutate({ path: `/agents/${a.id}/attest`, method: 'POST' })}>Atestar</button>
      {a.status === 'draft' && <button className="secondary" onClick={() => transition(a, 'approval')}>Enviar para aprovação</button>}
      {a.status === 'approval' && <button className="secondary" onClick={() => transition(a, 'active')}>Aprovar</button>}
      {a.status === 'quarantine' && <button className="secondary" onClick={() => transition(a, 'approval')}>Solicitar revisão</button>}
      {a.status !== 'quarantine' && a.status !== 'retired' && <button className="danger" onClick={() => transition(a, 'quarantine')}>Quarentenar</button>}
      {a.status !== 'retired' && <button className="secondary" onClick={() => transition(a, 'retired')}>Aposentar</button>}
      {a.status === 'retired' && <button className="danger" onClick={() => mutation.mutate({ path: `/agents/${a.id}`, method: 'DELETE' })}>Excluir</button>}</div></article>)}</div></>
}

function Graph({ links, agents, violations }: { links: Link[]; agents: Agent[]; violations: Violation[] }) {
  const names = [...new Set(links.flatMap(link => [link.source, link.target]))]
  const nodes: Node[] = names.map((name, i) => {
    const agent = agents.find(a => a.name === name)
    const hasViolation = agent && violations.some(v => v.agent_id === agent.id)
    return { id: name, position: { x: (i % 3) * 260, y: Math.floor(i / 3) * 130 }, data: { label: `${name}${hasViolation ? ' ⚠ Violação' : ''}` }, style: { border: hasViolation ? '2px solid #e34d59' : '1px solid #7c6dfa', borderRadius: 10, padding: 12, width: 200 } }
  })
  const edges: Edge[] = links.map(link => ({ id: String(link.id), source: link.source, target: link.target, label: link.kind, animated: violations.some(v => v.agent_id === link.agent_id), style: { stroke: violations.some(v => v.agent_id === link.agent_id) ? '#e34d59' : '#8175ec' } }))
  return <><h1>Mapa de relações</h1><p>Agentes com violações aparecem em vermelho; selecione os nós para explorar.</p><div className="graph"><ReactFlow nodes={nodes} edges={edges} fitView><Background /><Controls /></ReactFlow></div></>
}

function Costs({ agents, records, toolUsage, identity }: { agents: Agent[]; records: Tokenomics[]; toolUsage: ToolUsage[]; identity: Identity }) {
  const client = useQueryClient()
  const [period, setPeriod] = useState(records[0]?.period ?? new Date().toISOString().slice(0, 7))
  const [agentId, setAgentId] = useState(String(agents[0]?.id ?? ''))
  const [limit, setLimit] = useState('')
  const mutation = useMutation({
    mutationFn: () => request(`/agents/${agentId}/budgets/${period}`, identity, { method: 'PUT', body: JSON.stringify({ limit_usd: Number(limit) }) }),
    onSuccess: () => { void client.invalidateQueries(); setLimit('') },
  })
  const current = records.filter(r => r.period === period)
  const spend = current.reduce((sum, r) => sum + r.cost_usd, 0)
  const tokens = current.reduce((sum, r) => sum + r.tokens, 0)
  const alerts = current.filter(r => r.status === 'atenção' || r.status === 'excedido').length
  const tools = summarizeTools(toolUsage, period)
  return <><div className="toolbar"><div><h1>Tokenomics</h1><p>Governança de custos fictícios por ferramenta, agente e período.</p></div><label>Período <input type="month" value={period} onChange={e => setPeriod(e.target.value)} /></label></div>
    <Panel title="FinOps de ferramentas de IA"><p>Dados simulados, sem integração ou preços reais. Os custos de ferramentas e de agentes são visões independentes e não são somados para evitar dupla contagem.</p>
      <div className="metrics"><div className="metric"><span>Custo das ferramentas (US$)</span><strong>{tools.cost.toFixed(2)}</strong></div><div className="metric"><span>Licenças informadas</span><strong>{tools.seats.toLocaleString('pt-BR')}</strong></div><div className="metric"><span>Tokens informados (parcial)</span><strong>{tools.hasTokens ? tools.tokens.toLocaleString('pt-BR') : 'Não informado'}</strong></div></div>
      {tools.tools.length ? tools.tools.map(tool => <div className="row" key={tool.id}><strong>{tool.tool}</strong><span>{tool.provider} · {tool.billing_type} · {tool.seats !== null ? `${tool.seats} licenças` : tool.tokens !== null ? `${tool.tokens.toLocaleString('pt-BR')} tokens` : 'Uso não informado'}</span><span>US$ {tool.cost_usd.toFixed(2)}</span></div>) : <p>Não há dados de ferramentas para este período.</p>}
    </Panel>
    <h2>Governança por agente</h2><div className="metrics"><div className="metric"><span>Custo dos agentes (US$)</span><strong>{spend.toFixed(2)}</strong></div><div className="metric"><span>Tokens dos agentes</span><strong>{tokens.toLocaleString('pt-BR')}</strong></div><div className="metric"><span>Alertas de orçamento</span><strong>{alerts}</strong></div></div>
    <Panel title="Definir orçamento mensal"><p>Alertas em 80% e 100% do orçamento. Limites são informativos e não interrompem consumo.</p><ErrorMessage error={mutation.error} /><form className="inline-form" onSubmit={e => { e.preventDefault(); mutation.mutate() }}><select aria-label="Agente para orçamento" value={agentId} onChange={e => setAgentId(e.target.value)} required>{agents.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}</select><input aria-label="Orçamento em dólares" type="number" min="0.01" max="1000000" step="0.01" placeholder="Orçamento em US$" value={limit} onChange={e => setLimit(e.target.value)} required /><button disabled={mutation.isPending || !period}>Salvar orçamento</button></form></Panel>
    <Panel title="Consumo e orçamento por agente">{current.length ? current.map(r => <div className="row" key={`${r.agent_id}-${r.period}`}><strong>{agents.find(a => a.id === r.agent_id)?.name ?? `Agente ${r.agent_id}`}</strong><span>{r.tokens.toLocaleString('pt-BR')} tokens · US$ {r.cost_usd.toFixed(2)} · {r.cost_per_million === null ? 'Sem custo unitário' : `US$ ${r.cost_per_million.toFixed(2)} / 1M tokens`} · {r.budget_usd === null ? 'Sem orçamento' : `Orçamento US$ ${r.budget_usd.toFixed(2)} (${r.percent}%)`}</span><span className={`badge ${r.status === 'excedido' || r.status === 'atenção' ? 'shadow' : ''}`}>{r.status}</span></div>) : <p>Não há consumo nem orçamento para este período.</p>}</Panel></>
}

function App() {
  const [identity, setIdentity] = useState<Identity>({ role: 'security', actor: 'Segurança' })
  const agents = useData<Agent[]>('/agents', identity)
  const violations = useData<Violation[]>('/violations', identity)
  const policies = useData<Policy[]>('/policies', identity)
  const permissions = useData<Permission[]>('/permissions', identity)
  const links = useData<Link[]>('/links', identity)
  const connectors = useData<Connector[]>('/connectors', identity)
  const incidents = useData<Incident[]>('/incidents', identity)
  const usage = useData<Usage[]>('/usage', identity)
  const tokenomics = useData<Tokenomics[]>('/tokenomics', identity)
  const toolUsage = useData<ToolUsage[]>('/tool-usage', identity)
  const audit = useData<Audit[]>('/audit', identity)
  const queries = [agents, violations, policies, permissions, links, connectors, incidents, usage, tokenomics, toolUsage, audit]
  const error = queries.find(q => q.error)?.error
  const agentName = (id: number) => agents.data?.find(a => a.id === id)?.name ?? `Agente ${id}`
  return <div className="layout"><aside><div className="brand"><span>◈</span> AgentGov <small>POC</small></div><p>Governança de IA</p><nav>{navigation.map(([path, label]) => <NavLink key={path} to={path} end={path === '/'}>{label}</NavLink>)}</nav><div className="sidebar-note">Dados e identidade fictícios.<br />Não utilizar em produção.</div></aside>
    <main><header><span>Ambiente de demonstração</span><div className="identity"><label>Papel <select value={identity.role} onChange={e => setIdentity({ ...identity, role: e.target.value })}><option value="admin">Admin</option><option value="security">Segurança</option><option value="owner">Dono</option><option value="viewer">Observador</option></select></label><label>Ator <input value={identity.actor} onChange={e => setIdentity({ ...identity, actor: e.target.value })} /></label></div></header>
    <div className="content">{error ? <ErrorMessage error={error} /> : queries.some(q => q.isLoading) ? <p>Carregando dados...</p> : <Routes>
      <Route path="/" element={<Dashboard agents={agents.data!} violations={violations.data!} incidents={incidents.data!} usage={usage.data!} />} />
      <Route path="/registry" element={<Registry agents={agents.data!} identity={identity} />} />
      <Route path="/graph" element={<Graph links={links.data!} agents={agents.data!} violations={violations.data!} />} />
      <Route path="/access" element={<><h1>Controle de acesso</h1><p>Permissões fictícias; agentes inativos ou com risco ≥ 80 são bloqueados na simulação.</p><Panel title="Permissões e condições">{permissions.data!.map(p => <div className="row" key={p.id}><strong>{agentName(p.agent_id)}</strong><span>{p.resource} · {p.scope} · {p.role} · {p.condition}</span><span className="badge">{agents.data!.find(a => a.id === p.agent_id)?.status === 'active' && (agents.data!.find(a => a.id === p.agent_id)?.risk_score ?? 100) < 80 ? 'Permitido' : 'Bloqueado'}</span></div>)}</Panel></>} />
      <Route path="/policies" element={<><h1>Políticas e violações</h1><Panel title="Templates">{policies.data!.map(p => <div className="row" key={p.id}><strong>{p.name}</strong><span>{p.description}</span></div>)}</Panel><Panel title="Violações detectadas">{violations.data!.map(v => <div className="row" key={v.id}><strong>{agentName(v.agent_id)} · {policies.data!.find(p => p.id === v.policy_id)?.name}</strong><span>{v.detail}</span><span className="badge shadow">{v.severity}</span></div>)}</Panel></>} />
      <Route path="/security" element={<><h1>Segurança e risco</h1><p>Classificações e model cards ilustrativos; não representam uma avaliação de conformidade.</p><Panel title="Incidentes">{incidents.data!.map(i => <div className="row" key={i.id}><strong>{i.title}</strong><span>{agentName(i.agent_id)} · {i.severity} · {i.status}</span></div>)}</Panel><Panel title="Classificação e model cards">{agents.data!.map(a => <div className="row" key={a.id}><strong>{a.name} · {a.risk_score}/100 · {a.risk_classification}</strong><span>{a.model_card || 'Model card pendente'}</span></div>)}</Panel></>} />
      <Route path="/interop" element={<><h1>Interoperabilidade</h1><Panel title="Catálogo de conectores">{connectors.data!.map(c => <div className="row" key={c.id}><strong>{c.name} · {c.protocol}</strong><span>{c.description} Agentes: {c.agents}.</span></div>)}</Panel></>} />
      <Route path="/tokenomics" element={<Costs agents={agents.data!} records={tokenomics.data!} toolUsage={toolUsage.data!} identity={identity} />} />
      <Route path="/audit" element={<><h1>Auditoria</h1><Panel title="Log de auditoria">{audit.data!.length ? audit.data!.map(a => <div className="row" key={a.id}><strong>{a.action} · {agentName(a.agent_id)}</strong><span>{new Date(a.timestamp).toLocaleString('pt-BR')} · {a.actor} · {a.detail}</span></div>) : <p>Ainda não há eventos. Faça uma alteração para iniciar o histórico.</p>}</Panel></>} />
    </Routes>}</div></main></div>
}

export default App
