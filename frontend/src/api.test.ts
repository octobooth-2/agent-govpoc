import { afterEach, describe, expect, it, vi } from 'vitest'
import { request, statusLabels } from './api'

afterEach(() => vi.unstubAllGlobals())

describe('API', () => {
  it('envia identidade fictícia e apresenta erros da API', async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Sem permissão' }), { status: 403 }))
    vi.stubGlobal('fetch', fetch)
    await expect(request('/agents', { role: 'viewer', actor: 'Teste' })).rejects.toThrow('Sem permissão')
    expect(fetch.mock.calls[0][1].headers['X-Role']).toBe('viewer')
  })

  it('reconhece resposta sem conteúdo', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })))
    await expect(request('/agents/1', { role: 'admin', actor: 'Teste' }, { method: 'DELETE' })).resolves.toBeUndefined()
    expect(statusLabels.quarantine).toBe('Quarentena')
  })
})
