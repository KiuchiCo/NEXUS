export function ago(iso?: string | null): string {
  if (!iso) return '—'
  const s = (Date.now() - new Date(iso).getTime()) / 1000
  if (s < 45) return 'just now'
  if (s < 3600) return `${Math.round(s / 60)}m ago`
  if (s < 86400) return `${Math.round(s / 3600)}h ago`
  if (s < 86400 * 7) return `${Math.round(s / 86400)}d ago`
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

export function date(iso?: string | null): string {
  return iso ? new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : '—'
}

export function datetime(iso?: string | null): string {
  return iso ? new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—'
}

export const plural = (n: number, w: string) => `${n.toLocaleString()} ${w}${n === 1 ? '' : 's'}`

/** Where a record of a given type lives in the app. */
export function hrefFor(refType?: string | null, refId?: number | null): string | null {
  if (!refType || !refId) return null
  switch (refType) {
    case 'memory': return `/memory?open=${refId}`
    case 'project': return `/projects/${refId}`
    case 'task': return `/tasks?open=${refId}`
    case 'decision': return `/decisions?open=${refId}`
    case 'document': return `/documents?open=${refId}`
    case 'agent': return `/agents/${refId}`
    case 'conversation': return `/intelligence/${refId}`
    default: return null
  }
}

/** Minimal, safe markdown → React-free HTML (escapes first, then formats). */
export function md(src: string): string {
  const esc = src.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  const blocks = esc.split(/```/)
  return blocks.map((b, i) => {
    if (i % 2) return `<pre><code>${b.replace(/^\w*\n/, '')}</code></pre>`
    const lines = b.split('\n')
    let out = '', list: 'ul' | 'ol' | null = null
    const close = () => { if (list) { out += `</${list}>`; list = null } }
    for (const raw of lines) {
      const line = raw
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/`([^`]+)`/g, '<code>$1</code>')
        .replace(/\[(memory|document|decision|task|project|conversation)#(\d+)\]/g,
          (_, t, id) => `<a class="text-accent underline decoration-accent/30 underline-offset-2" href="${hrefFor(t, +id)}">${t}#${id}</a>`)
      const h = line.match(/^(#{1,3})\s+(.*)/)
      const ul = line.match(/^\s*[-*•]\s+(.*)/)
      const ol = line.match(/^\s*\d+[.)]\s+(.*)/)
      if (h) { close(); out += `<h3>${h[2]}</h3>` }
      else if (ul) { if (list !== 'ul') { close(); out += '<ul>'; list = 'ul' } out += `<li>${ul[1]}</li>` }
      else if (ol) { if (list !== 'ol') { close(); out += '<ol>'; list = 'ol' } out += `<li>${ol[1]}</li>` }
      else if (line.trim() === '') { close() }
      else { close(); out += `<p>${line}</p>` }
    }
    close()
    return out
  }).join('')
}

import { useEffect, useState } from 'react'

/** Value that only updates after `ms` without changes (for search-as-you-type). */
export function useDebounced<T>(value: T, ms = 400): T {
  const [v, setV] = useState(value)
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t) }, [value, ms])
  return v
}
