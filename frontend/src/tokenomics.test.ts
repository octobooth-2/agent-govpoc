import { describe, expect, it } from 'vitest'
import type { ToolUsage } from './api'
import { summarizeTools } from './tokenomics'

const records: ToolUsage[] = [
  { id: 1, tool: 'GitHub Copilot', provider: 'GitHub', period: '2026-11', billing_type: 'licenças', seats: 4, tokens: null, cost_usd: 80 },
  { id: 2, tool: 'Claude Code', provider: 'Anthropic', period: '2026-11', billing_type: 'tokens', seats: null, tokens: 1000, cost_usd: 3 },
  { id: 3, tool: 'ChatGPT', provider: 'OpenAI', period: '2026-10', billing_type: 'licenças', seats: 2, tokens: null, cost_usd: 40 },
]

describe('resumo de ferramentas', () => {
  it('filtra o mês e soma apenas os valores informados', () => {
    expect(summarizeTools(records, '2026-11')).toEqual({
      tools: records.slice(0, 2), cost: 83, seats: 4, tokens: 1000, hasTokens: true,
    })
  })

  it('distingue tokens indisponíveis de consumo zero', () => {
    expect(summarizeTools(records, '2026-10')).toMatchObject({ cost: 40, tokens: 0, hasTokens: false })
    expect(summarizeTools(records, '2026-12')).toMatchObject({ tools: [], cost: 0, hasTokens: false })
  })
})
