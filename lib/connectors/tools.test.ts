import { afterEach, describe, expect, it, vi } from 'vitest'
vi.mock('@/lib/connectors/store', () => ({ getConnectorStatuses: vi.fn(), getCredential: vi.fn() }))
vi.mock('@/lib/connectors/notion', () => ({ authorizedNotionFetch: vi.fn(), authorizedNotionReadBlocks: vi.fn() }))
import { getConnectorStatuses, getCredential } from './store'
import { executeConnectorTool, getConnectorTools } from './tools'
afterEach(() => { vi.resetAllMocks(); vi.unstubAllGlobals() })
describe('authorized PR radar connector', () => {
  it('offers no tools without a connected provider', async () => {
    vi.mocked(getConnectorStatuses).mockResolvedValue([])
    expect(await getConnectorTools('tenant-a')).toEqual([])
    expect(getConnectorStatuses).toHaveBeenCalledWith('tenant-a')
  })
  it('fails closed if credentials were removed', async () => {
    vi.mocked(getCredential).mockResolvedValue(null)
    await expect(executeConnectorTool('tenant-a', 'pr_radar', { query: '品牌报道' })).rejects.toMatchObject({ code: 'TAVILY_NOT_CONNECTED' })
  })
  it('uses the requested tenant credential and returns bounded deduplicated evidence', async () => {
    vi.mocked(getCredential).mockResolvedValue({ id: 'x', secret: 'test-key', encryptedSecret: 'ciphertext', createdBy: null, metadata: {} })
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ results: [
      { title: '品牌新闻', url: 'https://a.test/?id=1&utm_source=x', content: '待核查' },
      { title: '品牌新闻', url: 'https://a.test/?id=1', content: '待核查' }
    ] })))
    vi.stubGlobal('fetch', fetcher)
    const result = await executeConnectorTool('tenant-a', 'pr_radar', { query: '品牌报道' }) as { items: unknown[] }
    expect(getCredential).toHaveBeenCalledWith('tenant-a', 'tavily')
    expect(fetcher).toHaveBeenCalledWith('https://api.tavily.com/search', expect.objectContaining({ method: 'POST' }))
    expect(result.items).toHaveLength(1)
    expect(JSON.stringify(result)).not.toContain('test-key')
  })
  it('rejects arbitrary tool names and invalid arguments before fetching', async () => {
    await expect(executeConnectorTool('tenant-a', 'fetch_url', { query: 'https://internal' })).rejects.toMatchObject({ code: 'TOOL_NOT_ALLOWED' })
    await expect(executeConnectorTool('tenant-a', 'pr_radar', { query: 'x' })).rejects.toMatchObject({ code: 'TOOL_ARGUMENT_INVALID' })
    expect(getCredential).not.toHaveBeenCalled()
  })
  it('reports upstream errors without exposing upstream responses', async () => {
    vi.mocked(getCredential).mockResolvedValue({ id: 'x', secret: 'test-key', encryptedSecret: 'ciphertext', createdBy: null, metadata: {} })
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('sensitive upstream detail', { status: 429 })))
    await expect(executeConnectorTool('tenant-a', 'pr_radar', { query: '品牌报道' })).rejects.toMatchObject({ code: 'TAVILY_SEARCH_FAILED' })
  })
})
