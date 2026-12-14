import { access, readFile } from 'node:fs/promises'
import { describe, expect, it } from 'vitest'
import { loadKnowledge, selectKnowledgeFiles } from './knowledge'
describe('public skill knowledge routing', () => {
  it('loads all supported workflows without broken file references', async () => {
    for (const question of ['公关策略 strategy', '舆情危机 crisis', '新闻稿 press', '社交 social', '领导沟通 communication', 'CEO 演讲', 'GEO', '品牌报道雷达']) {
      expect((await loadKnowledge(question)).length).toBeGreaterThan(100)
    }
  })
  it('routes radar queries and never accepts user-supplied paths', () => {
    expect(selectKnowledgeFiles('报道监测')).toContain('references/pr-radar.md')
    expect(selectKnowledgeFiles('../../.env.local')).not.toContain('.env.local')
  })
  it('keeps all workflow paths named in SKILL.md readable', async () => {
    const skill = await readFile('SKILL.md', 'utf8')
    expect(skill).toMatch(/^---\nname: brand-pr\ndescription:/)
    const paths = skill.match(/(?:references|commands|workflows)\/[a-z-]+\.md/g) ?? []
    expect(paths.length).toBeGreaterThan(5)
    await Promise.all(paths.map(file => access(file)))
  })
})
