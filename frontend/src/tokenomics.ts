import type { ToolUsage } from './api'

export function summarizeTools(records: ToolUsage[], period: string) {
  const tools = records.filter(record => record.period === period)
  return {
    tools,
    cost: tools.reduce((total, record) => total + record.cost_usd, 0),
    seats: tools.reduce((total, record) => total + (record.seats ?? 0), 0),
    tokens: tools.reduce((total, record) => total + (record.tokens ?? 0), 0),
    hasTokens: tools.some(record => record.tokens !== null),
  }
}
