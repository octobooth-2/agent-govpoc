export type Status = 'draft' | 'approval' | 'active' | 'quarantine' | 'retired'
export interface Agent {
  id: number; agent_id: string; name: string; origin: string; owner: string; version: string
  description: string; status: Status; registered: boolean; risk_score: number
  risk_classification: string; model_card: string; attested_at: string | null
}
export interface Policy { id: number; name: string; description: string }
export interface Violation { id: number; agent_id: number; policy_id: number; detail: string; severity: string }
export interface Permission { id: number; agent_id: number; resource: string; scope: string; role: string; condition: string }
export interface Link { id: number; source: string; target: string; kind: string; agent_id: number | null }
export interface Connector { id: number; name: string; protocol: string; agents: string; description: string }
export interface Incident { id: number; agent_id: number; title: string; severity: string; status: string }
export interface Usage { id: number; agent_id: number; period: string; tokens: number; cost_usd: number }
export interface ToolUsage { id: number; tool: string; provider: string; period: string; billing_type: string; seats: number | null; tokens: number | null; cost_usd: number }
export interface Tokenomics { agent_id: number; period: string; tokens: number; cost_usd: number; budget_usd: number | null; percent: number | null; status: string; cost_per_million: number | null }
export interface Audit { id: number; timestamp: string; actor: string; action: string; agent_id: number; detail: string }
export interface Identity { role: string; actor: string }

export async function request<T>(path: string, identity: Identity, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', 'X-Role': identity.role, 'X-Actor': encodeURIComponent(identity.actor), ...options.headers },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null
    throw new Error(typeof body?.detail === 'string' ? body.detail : `Erro HTTP ${response.status}`)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const statusLabels: Record<Status, string> = {
  draft: 'Rascunho', approval: 'Em aprovação', active: 'Ativo', quarantine: 'Quarentena', retired: 'Aposentado',
}
