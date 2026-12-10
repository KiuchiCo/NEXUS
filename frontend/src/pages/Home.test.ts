import { describe, expect, it } from 'vitest'
import { buildScene, previewGraph } from './Home'

describe('buildScene', () => {
  const nodes = [
    { id: 1, kind: 'project', label: 'A' }, { id: 2, kind: 'project', label: 'B' },
    { id: 3, kind: 'memory', label: 'only A' }, { id: 4, kind: 'task', label: 'A and B' }, { id: 5, kind: 'decision', label: 'via task' },
  ]
  const edges = [{ source: 3, target: 1 }, { source: 4, target: 1 }, { source: 4, target: 2 }, { source: 5, target: 4 }]
  const { pts, links } = buildScene(nodes, edges)
  const at = (id: number) => pts.find(p => p.node?.id === id)!

  it('makes one core per project and a dust cloud per item', () => {
    expect(pts.filter(p => p.core)).toHaveLength(2)
    expect(pts.filter(p => !p.node)).toHaveLength(3 * 18)
    expect(links).toHaveLength(4)
  })

  it('puts an item shared by two projects between them', () => {
    const a = at(1), b = at(2), s = at(4)
    const mid = Math.hypot(s.x - (a.x + b.x) / 2, s.y - (a.y + b.y) / 2, s.z - (a.z + b.z) / 2)
    expect(mid).toBeLessThan(Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z) / 2)
  })

  it('is the same on every load', () => {
    expect(buildScene(nodes, edges).pts.map(p => p.x)).toEqual(pts.map(p => p.x))
  })
})


describe('previewGraph', () => {
  it('always keeps every project, even unconnected ones, and drops loose items', () => {
    const g = previewGraph({
      nodes: [{ id: 1, kind: 'project' }, { id: 2, kind: 'project' }, { id: 3, kind: 'memory' }, { id: 4, kind: 'memory' }, { id: 5, kind: 'topic' }],
      edges: [{ source: 3, target: 1 }, { source: 4, target: 5 }],
    })
    expect(g.nodes.map(n => n.id)).toEqual([1, 2, 3])  // project 2 has no links but stays; memory 4 only links to a topic
    expect(buildScene(g.nodes, g.edges).pts.filter(p => p.core)).toHaveLength(2)  // a core is drawn for each project
  })
})

describe('project colours', () => {
  it('colours each project and everything linked to it', async () => {
    const { ownerColors } = await import('../lib/projectColor')
    const nodes = [{ id: 1, kind: 'project', props: { color: '#ff0000' } }, { id: 2, kind: 'project', props: { color: '#00ff00' } },
      { id: 3, kind: 'memory' }, { id: 4, kind: 'task' }, { id: 5, kind: 'memory' }]
    const edges = [{ source: 3, target: 1 }, { source: 2, target: 4 }, { source: 3, target: 2 }]
    const c = ownerColors(nodes, edges)
    expect([c.get(1), c.get(2), c.get(3), c.get(4), c.has(5)]).toEqual(['#ff0000', '#00ff00', '#ff0000', '#00ff00', false])
    const scene = buildScene(nodes, edges)
    expect(scene.pts.filter(p => p.core).map(p => p.color).sort()).toEqual(['#00ff00', '#ff0000'])
  })
})
