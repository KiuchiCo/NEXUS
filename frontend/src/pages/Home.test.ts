import { describe, expect, it } from 'vitest'
import { buildScene } from './Home'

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
