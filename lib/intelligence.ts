/** Independently implemented PR triage; no upstream code is included. */
export type NewsItem = { title: string; url: string | null; summary: string; publishedDate: string }

export function canonicalNewsUrl(raw: string): string | null {
  try {
    const url = new URL(raw)
    if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) return null
    url.hash = ''
    for (const key of [...url.searchParams.keys()]) {
      if (/^utm_/i.test(key) || /^(fbclid|gclid)$/i.test(key)) url.searchParams.delete(key)
    }
    url.searchParams.sort()
    return url.toString()
  } catch { return null }
}

/** Merge URL variants only: matching headlines alone never proves syndication. */
export function buildIntelligence(items: NewsItem[], now = new Date()) {
  const grouped = new Map<string, NewsItem & { duplicateCount: number }>()
  for (const item of items) {
    const url = item.url && canonicalNewsUrl(item.url)
    if (!url) continue
    const existing = grouped.get(url)
    if (existing) { existing.duplicateCount++; continue }
    grouped.set(url, { ...item, url, duplicateCount: 1 })
  }
  return {
    checkedAt: now.toISOString(),
    coverage: '单次网页搜索样本；不是全网监测。URL 去重不等于完成转载溯源。',
    items: [...grouped.values()].map(item => {
      const text = `${item.title} ${item.summary}`
      const risk = /召回|处罚|投诉|造假|事故|泄露|诉讼|违规|recall|fraud|breach/i.test(text)
      const date = item.publishedDate ? Date.parse(item.publishedDate) : NaN
      return {
        ...item,
        publishedDate: Number.isFinite(date) && date <= now.getTime() ? item.publishedDate : null,
        dateStatus: !Number.isFinite(date) ? '未提供可解析日期' : date > now.getTime() ? '日期异常，需核验' : '搜索服务提供，原文待核验',
        sourceType: '待核验：须查看原文署名、首发来源与商业合作披露',
        verification: '仅搜索摘要，未读取或核实原文',
        priority: risk ? '优先人工核查' : '常规研判',
        reason: risk ? '摘要出现风险词；不代表负面事实成立' : '按品牌关联、实质新增信息和新闻价值进一步判断',
        nextAction: risk ? '核对原文与业务事实，确认影响及责任人，再决定回应' : '核对首发与日期，提炼消费者价值、传播角度和证据缺口'
      }
    })
  }
}
