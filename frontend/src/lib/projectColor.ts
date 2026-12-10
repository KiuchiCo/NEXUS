/** Colour of every graph node by its project: a project node uses its own colour, anything linked to a project takes that
 *  project's (the first, when shared). Nodes with no project are absent: callers fall back to their kind colour. */
export function ownerColors(nodes: any[], edges: any[]): Map<number, string> {
  const own = new Map<number, string>(nodes.filter(n => n.kind === 'project' && n.props?.color).map(n => [n.id, n.props.color]))
  const out = new Map(own)
  for (const e of edges) {
    for (const [a, b] of [[e.source, e.target], [e.target, e.source]]) if (own.has(b) && !out.has(a)) out.set(a, own.get(b)!)
  }
  return out
}

export const rgba = (hex: string, a: number) => {
  const n = parseInt(hex.slice(1), 16)
  return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`
}
