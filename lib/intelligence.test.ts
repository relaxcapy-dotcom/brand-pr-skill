import { describe, expect, it } from 'vitest'
import { buildIntelligence, canonicalNewsUrl } from './intelligence'
const news = (url: string, title = '品牌发布新产品', publishedDate = '') => ({ url, title, summary: '', publishedDate })
describe('PR radar evidence boundaries', () => {
  it('merges tracking variants while preserving article identifiers and distinct reports', () => {
    const report = buildIntelligence([news('https://a.test/?id=1&utm_source=x#top'), news('https://a.test/?utm_medium=y&id=1'), news('https://a.test/?id=2')])
    expect(report.items).toHaveLength(2)
    expect(report.items[0].duplicateCount).toBe(2)
  })
  it('rejects unsafe links and leaves same-title reports separate', () => {
    expect(canonicalNewsUrl('javascript:alert(1)')).toBeNull()
    expect(canonicalNewsUrl('https://secret@a.test')).toBeNull()
    expect(buildIntelligence([news('https://a.test'), news('https://b.test')]).items).toHaveLength(2)
  })
  it('marks dates and allegations as unverified rather than inventing facts', () => {
    const report = buildIntelligence([news('https://a.test', '疑似投诉', '2030-01-01'), news('https://b.test')], new Date('2026-12-14T00:00:00Z'))
    expect(report.items[0]).toMatchObject({ publishedDate: null, priority: '优先人工核查' })
    expect(report.items[0].reason).toContain('不代表')
    expect(report.items[1].publishedDate).toBeNull()
  })
})
