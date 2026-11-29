import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import cytoscape, { type Core } from 'cytoscape'
import { Expand, Link2, Maximize2, Network, Plus, Search, X } from 'lucide-react'
import { api } from '../lib/api'
import { hrefFor } from '../lib/format'
import { Badge, Button, cx, Dialog, EmptyState, ErrorState, Field, IconButton, Input, Loading, Select, useToast } from '../components/ui'

export const KIND_COLOR: Record<string, string> = {
  project: '#f5a524', memory: '#22d3ee', task: '#3b82f6', decision: '#ec4899', document: '#34d399', agent: '#a78bfa',
  conversation: '#94a3b8', topic: '#64748b', concept: '#e879f9', organisation: '#2dd4bf', person: '#fb7185', event: '#facc15',
  tool: '#818cf8', workflow: '#c084fc', integration: '#38bdf8',
  // Graphify codebase categories
  file: '#60a5fa', class: '#f472b6', function: '#a78bfa', module: '#94a3b8', dependency: '#475569', doc: '#34d399', rationale: '#facc15',
}
const color = (k: string) => KIND_COLOR[k] ?? '#64748b'
export const relLabel = (r: string) => r.toLowerCase().replace(/_/g, ' ')  // BELONGS_TO → “belongs to”

type G = { nodes: any[]; edges: any[] }

export default function GraphPage() {
  const [params, setParams] = useSearchParams()
  const focus = params.get('focus')
  const qc = useQueryClient()
  const meta = useQuery({ queryKey: ['graph', 'meta'], queryFn: () => api.get('/graph/meta') })
  const [kinds, setKinds] = useState<string[]>((params.get('kinds') ?? '').split(',').filter(Boolean))
  const [rels, setRels] = useState<string[]>([])
  const [selected, setSelected] = useState<number | null>(focus ? +focus : null)
  const [extra, setExtra] = useState<G>({ nodes: [], edges: [] })
  const [find, setFind] = useState('')
  const [adding, setAdding] = useState<null | 'entity' | 'edge'>(null)
  const view = params.get('view') === 'codebase' ? 'codebase' : 'runtime'
  const base = useQuery({ queryKey: ['graph', 'overview', kinds.join(), rels.join()], queryFn: () => api.get('/graph', { kinds: kinds.join(','), rels: rels.join(','), limit: 600 }) })
  const focused = useQuery({ queryKey: ['graph', 'hood', focus], queryFn: () => api.get(`/graph/neighborhood/${focus}`, { depth: 2 }), enabled: !!focus })

  const data: G = useMemo(() => {
    const nodes = new Map<number, any>(), edges = new Map<number, any>()
    for (const g of [base.data, focused.data, extra]) {
      g?.nodes.forEach((n: any) => nodes.set(n.id, n)); g?.edges.forEach((e: any) => edges.set(e.id, e))
    }
    const visRels = rels.length ? new Set(rels) : null
    // By default show the user's knowledge; built-in agents and chats appear when picked under "Show only".
    if (!kinds.length) for (const [id, n] of nodes) if (n.kind === 'agent' || n.kind === 'conversation') nodes.delete(id)
    return { nodes: [...nodes.values()], edges: [...edges.values()].filter(e => nodes.has(e.source) && nodes.has(e.target) && (!visRels || visRels.has(e.rel))) }
  }, [base.data, focused.data, extra, rels, kinds])

  const expand = async (id: number) => {
    const g = await api.get(`/graph/neighborhood/${id}`, { depth: 1 })
    setExtra(x => ({ nodes: [...x.nodes, ...g.nodes], edges: [...x.edges, ...g.edges] }))
  }
  const toggle = (list: string[], set: (v: string[]) => void, v: string) => set(list.includes(v) ? list.filter(x => x !== v) : [...list, v])

  if (view === 'codebase') return <CodebaseView onRuntime={() => setParams({})} />
  return (
    <div className="-mt-4 -mb-10 grid h-[calc(100vh-4rem)] md:-mx-8 lg:grid-cols-[250px_1fr_340px]">
      <aside className="hidden overflow-y-auto border-r border-line px-4 py-6 lg:block">
        <ViewSwitch view="runtime" onChange={() => setParams({ view: 'codebase' })} />
        <h1 className="text-[22px] font-semibold">Knowledge graph</h1>
        <p className="mb-5 mt-1 text-[12.5px] text-muted">Each dot is something NEXUS knows: a memory, project, task, document or decision. Lines show how they relate. Search, or click a dot to explore.</p>
        <div className="relative mb-5"><Search className="absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted" />
          <Input className="h-8 pl-8 text-[12.5px]" placeholder="Find something" aria-label="Find something in the graph" value={find} onChange={e => setFind(e.target.value)} /></div>
        {find.trim().length > 1 && <ul className="-mt-3 mb-5 space-y-0.5" aria-label="Matches">
          {data.nodes.filter(n => String(n.label).toLowerCase().includes(find.toLowerCase())).slice(0, 8).map(n => (
            <li key={n.id}><button onClick={() => setSelected(n.id)} className="flex w-full items-center gap-2 rounded px-2 py-1 text-left text-[12.5px] text-ink-2 hover:bg-sunken focus:bg-sunken">
              <span className="size-2 shrink-0 rounded-full" style={{ background: color(n.kind) }} /><span className="truncate">{n.label}</span></button></li>))}
          {!data.nodes.some(n => String(n.label).toLowerCase().includes(find.toLowerCase())) && <li className="px-2 text-[12px] text-muted">No matches in this view.</li>}
        </ul>}
        <div className="mb-2 text-[12px] font-medium text-ink-2">Show only</div>
        <ul className="mb-5 space-y-0.5">
          {Object.entries(meta.data?.kinds ?? {}).sort((a: any, b: any) => b[1] - a[1]).map(([k, n]: any) => (
            <li key={k}><button onClick={() => toggle(kinds, setKinds, k)}
              className={cx('flex w-full items-center gap-2 rounded px-2 py-1 text-[12.5px]', kinds.length && !kinds.includes(k) ? 'text-muted/60' : 'text-ink-2', kinds.includes(k) && 'bg-sunken')}>
              <span className="size-2.5 rounded-full" style={{ background: color(k) }} /><span className="flex-1 text-left capitalize">{k}</span><span className="text-muted">{n}</span></button></li>
          ))}
        </ul>
        <div className="mb-2 text-[12px] font-medium text-ink-2">Connection types</div>
        <ul className="space-y-0.5">
          {Object.entries(meta.data?.relations ?? {}).filter(([, n]: any) => n > 0).sort((a: any, b: any) => b[1] - a[1]).map(([r, n]: any) => (
            <li key={r}><button onClick={() => toggle(rels, setRels, r)}
              className={cx('flex w-full items-center rounded px-2 py-1 font-mono text-[11px]', rels.length && !rels.includes(r) ? 'text-muted/60' : 'text-ink-2', rels.includes(r) && 'bg-sunken')}>
              <span className="flex-1 text-left">{r}</span><span className="text-muted">{n}</span></button></li>
          ))}
        </ul>
        {(kinds.length > 0 || rels.length > 0 || extra.nodes.length > 0 || focus) && <Button size="sm" variant="ghost" className="mt-4" onClick={() => { setKinds([]); setRels([]); setExtra({ nodes: [], edges: [] }); setParams({}) }}>Reset view</Button>}
        <div className="mb-2 mt-6 text-[12px] font-medium text-ink-2">Project</div>
        <ProjectFilter onPick={nid => { setExtra({ nodes: [], edges: [] }); setParams({ focus: String(nid) }); setSelected(nid) }} />
        <div className="mt-6 flex flex-col gap-2">
          <Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setAdding('entity')}>Add concept</Button>
          <Button size="sm" icon={<Link2 className="size-3.5" />} onClick={() => setAdding('edge')}>Add relationship</Button>
        </div>
      </aside>

      <section className="relative min-h-[420px] bg-[radial-gradient(circle_at_1px_1px,#1c1c30_1px,transparent_0)] [background-size:22px_22px]">
        {base.isLoading ? <Loading className="justify-center" /> : base.isError ? <div className="p-6"><ErrorState error={base.error} /></div>
          : !data.nodes.length ? <div className="p-10"><EmptyState icon={<Network className="size-7" />} title="The graph is empty">Add memories, projects or documents and they will appear here, connected.</EmptyState></div>
          : <Canvas data={data} selected={selected == null ? null : String(selected)} find={find} onSelect={id => setSelected(id ? +id : null)} onExpand={id => expand(+id)} />}
      </section>

      <aside className="overflow-y-auto border-l border-line bg-surface">
        {selected ? <NodePanel id={selected} onNavigate={setSelected} onExpand={expand} onClose={() => setSelected(null)} />
          : <div className="p-6 text-[13px] text-muted"><h2 className="mb-2 font-semibold text-[18px] text-ink">Explore</h2>Select a node to see its details and relationships. Double-click (double-tap on a phone) a node to expand its neighbourhood. Scroll or pinch to zoom, drag to pan.</div>}
      </aside>
      {adding && <AddDialog mode={adding} selected={selected} onClose={() => { setAdding(null); qc.invalidateQueries({ queryKey: ['graph'] }) }} />}
    </div>
  )
}

function Canvas({ data, selected, find, onSelect, onExpand }: { data: G; selected: string | null; find: string; onSelect: (id: string | null) => void; onExpand: (id: string) => void }) {
  const ref = useRef<HTMLDivElement>(null)
  const cy = useRef<Core | null>(null)
  const handlers = useRef({ onSelect, onExpand })
  handlers.current = { onSelect, onExpand }

  useEffect(() => {
    cy.current = cytoscape({
      container: ref.current, wheelSensitivity: 0.25, minZoom: 0.15, maxZoom: 3,
      style: [
        { selector: 'node', style: { 'background-color': 'data(color)', width: 'data(size)', height: 'data(size)', label: 'data(label)', 'font-family': 'Inter Variable, sans-serif',
          'font-size': 10, color: '#c3c1d9', 'text-valign': 'bottom', 'text-margin-y': 4, 'text-max-width': '120px', 'text-wrap': 'ellipsis',
          'border-width': 2, 'border-color': '#06060b', 'text-background-color': '#06060b', 'text-background-opacity': 0.7, 'underlay-color': 'data(color)', 'underlay-opacity': 0.18, 'underlay-padding': 5, 'text-background-padding': '1px' } },
        { selector: 'edge', style: { width: 1, 'line-color': '#3b3b66', 'curve-style': 'bezier', 'target-arrow-shape': 'triangle', 'target-arrow-color': '#3b3b66', 'arrow-scale': 0.6 } },
        { selector: '.faded', style: { opacity: 0.15 } },
        { selector: 'node.hl', style: { 'border-color': '#c4b5fd', 'border-width': 2, 'underlay-opacity': 0.4 } as any },
        { selector: 'edge.hl', style: { 'line-color': '#a78bfa', 'target-arrow-color': '#a78bfa', width: 1.6, label: 'data(rel)', 'font-size': 8, color: '#c4b5fd', 'text-rotation': 'autorotate', 'text-background-color': '#06060b', 'text-background-opacity': 1 } },
        { selector: 'node.match', style: { 'border-color': '#f5a524', 'border-width': 3 } },
      ],
    })
    cy.current.on('tap', 'node', e => handlers.current.onSelect(e.target.id()))
    cy.current.on('dbltap', 'node', e => handlers.current.onExpand(e.target.id()))
    cy.current.on('tap', e => { if (e.target === cy.current) handlers.current.onSelect(null) })
    return () => cy.current?.destroy()
  }, [])

  useEffect(() => {
    const c = cy.current!
    const deg = new Map<string | number, number>()
    data.edges.forEach(e => { deg.set(e.source, (deg.get(e.source) ?? 0) + 1); deg.set(e.target, (deg.get(e.target) ?? 0) + 1) })
    // Re-added nodes keep their old positions; only genuinely new nodes trigger a layout.
    const prev = new Map(c.nodes().map(n => [n.id(), { ...n.position() }]))
    c.batch(() => {
      c.elements().remove()
      c.add([
        ...data.nodes.map(n => ({ data: { id: String(n.id), label: n.label, color: color(n.kind), size: 8 + Math.min(20, Math.sqrt(deg.get(n.id) ?? 0) * 3.2) },
          position: prev.get(String(n.id)) })),
        ...data.edges.map(e => ({ data: { id: `e${e.id}`, source: String(e.source), target: String(e.target), rel: relLabel(e.rel) } })),
      ])
    })
    const fresh = data.nodes.some(n => !prev.has(String(n.id)))
    if (fresh) c.layout({ name: 'cose', animate: false, nodeRepulsion: () => 9000, idealEdgeLength: () => 70, padding: 40, randomize: prev.size === 0 } as any).run()
  }, [data])

  useEffect(() => {
    const c = cy.current!
    c.elements().removeClass('faded hl')
    if (selected == null) return
    const n = c.getElementById(String(selected))
    if (!n.length) return
    const hood = n.closedNeighborhood()
    c.elements().not(hood).addClass('faded')
    hood.addClass('hl')
    c.animate({ center: { eles: n }, duration: 250 } as any)
  }, [selected, data])

  useEffect(() => {
    const c = cy.current!
    c.nodes().removeClass('match')
    if (find.trim().length < 2) return
    const m = c.nodes().filter(n => String(n.data('label')).toLowerCase().includes(find.toLowerCase()))
    m.addClass('match')
    if (m.length) c.animate({ fit: { eles: m, padding: 80 }, duration: 250 } as any)
  }, [find])

  return (
    <>
      <div ref={ref} className="absolute! inset-0" aria-label="Interactive knowledge graph" />
      <div className="absolute bottom-4 left-4 flex flex-wrap gap-x-3 gap-y-1 rounded-md border border-line bg-surface/90 px-3 py-2 text-[11.5px] text-ink-2 backdrop-blur">
        {[...new Set(data.nodes.map(n => n.kind))].map(k => <span key={k} className="flex items-center gap-1.5 capitalize"><span className="size-2 rounded-full" style={{ background: color(k) }} />{k}</span>)}
      </div>
      <IconButton label="Fit to screen" className="absolute right-4 top-4 border border-line bg-surface" onClick={() => cy.current?.fit(undefined, 40)}><Maximize2 className="size-4" /></IconButton>
    </>
  )
}

function NodePanel({ id, onNavigate, onExpand, onClose }: { id: number; onNavigate: (id: number) => void; onExpand: (id: number) => void; onClose: () => void }) {
  const q = useQuery({ queryKey: ['graph', 'node', id], queryFn: () => api.get(`/graph/nodes/${id}`) })
  const qc = useQueryClient()
  const unlink = useMutation({ mutationFn: (eid: number) => api.del(`/graph/edges/${eid}`), onSuccess: () => qc.invalidateQueries({ queryKey: ['graph'] }) })
  if (q.isLoading) return <Loading />
  if (q.isError) return <div className="p-5"><ErrorState error={q.error} /></div>
  const { node, record, relationships, associated } = q.data
  const href = hrefFor(node.ref_type, node.ref_id)
  return (
    <div className="p-5">
      <div className="mb-3 flex items-start justify-between gap-2">
        <div className="min-w-0"><Badge className="mb-1.5" tone="violet"><span className="size-1.5 rounded-full" style={{ background: color(node.kind) }} />{node.kind}</Badge>
          <h2 className="font-semibold text-[20px] leading-snug">{node.label}</h2></div>
        <IconButton label="Close" onClick={onClose}><X className="size-4" /></IconButton>
      </div>
      <div className="mb-5 flex gap-2">
        {href && <Link to={href}><Button size="sm" variant="primary">Open {node.kind}</Button></Link>}
        <Button size="sm" icon={<Expand className="size-3.5" />} onClick={() => onExpand(id)}>Expand</Button>
      </div>
      {record && (
        <div className="mb-5 rounded-md bg-sunken/70 p-3 text-[12.5px] text-ink-2">
          {(record.content ?? record.description ?? record.decision ?? record.summary ?? '').slice(0, 320) || <span className="text-muted">No description.</span>}
          <div className="mt-2 flex flex-wrap gap-1.5">{record.status && <Badge>{record.status}</Badge>}{record.type && <Badge>{record.type}</Badge>}{record.layer && <Badge>{record.layer}</Badge>}</div>
        </div>
      )}
      <div className="mb-2 text-[12px] font-medium text-ink-2">Relationships · {relationships.length}</div>
      <ul className="mb-5 space-y-1">
        {relationships.map((r: any) => (
          <li key={r.edge.id} className="group flex items-center gap-2 rounded px-1.5 py-1 text-[12.5px] hover:bg-sunken">
            <span className="w-24 shrink-0 font-mono text-[10.5px] text-muted">{r.direction === 'out' ? '→' : '←'} {relLabel(r.edge.rel)}</span>
            <span className="size-2 shrink-0 rounded-full" style={{ background: color(r.node.kind) }} />
            <button className="min-w-0 flex-1 truncate text-left hover:text-accent" onClick={() => onNavigate(r.node.id)}>{r.node.label}</button>
            <button aria-label="Remove relationship" className="hidden text-muted hover:text-bad group-hover:block" onClick={() => unlink.mutate(r.edge.id)}><X className="size-3" /></button>
          </li>
        ))}
      </ul>
      <div className="space-y-1 text-[12px] text-muted">{Object.entries(associated).map(([k, v]: any) => <div key={k}>{v.length} associated {k}{v.length > 1 ? 's' : ''}</div>)}</div>
    </div>
  )
}

function AddDialog({ mode, selected, onClose }: { mode: 'entity' | 'edge'; selected: number | null; onClose: () => void }) {
  const toast = useToast()
  const meta = useQuery({ queryKey: ['graph', 'meta'], queryFn: () => api.get('/graph/meta') })
  const [kind, setKind] = useState('concept')
  const [label, setLabel] = useState('')
  const [src, setSrc] = useState<any>(null)
  const [tgt, setTgt] = useState<any>(null)
  const [rel, setRel] = useState('RELATED_TO')
  const node = useQuery({ queryKey: ['graph', 'node', selected], queryFn: () => api.get(`/graph/nodes/${selected}`), enabled: !!selected && mode === 'edge' })
  useEffect(() => { if (node.data && !src) setSrc(node.data.node) }, [node.data, src])
  const save = useMutation({
    mutationFn: () => mode === 'entity' ? api.post('/graph/entities', { kind, label }) : api.post('/graph/edges', { source_id: src.id, target_id: tgt.id, rel }),
    onSuccess: () => { toast(mode === 'entity' ? 'Concept added' : 'Relationship created'); onClose() }, onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <Dialog open onClose={onClose} title={mode === 'entity' ? 'Add concept' : 'Add relationship'}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" loading={save.isPending} disabled={mode === 'entity' ? !label.trim() : !src || !tgt} onClick={() => save.mutate()}>Save</Button></>}>
      {mode === 'entity' ? (
        <div className="space-y-4">
          <Field label="Kind"><Select value={kind} onChange={e => setKind(e.target.value)}>{meta.data?.entity_kinds.map((k: string) => <option key={k}>{k}</option>)}</Select></Field>
          <Field label="Label"><Input autoFocus value={label} onChange={e => setLabel(e.target.value)} /></Field>
        </div>
      ) : (
        <div className="space-y-4">
          <NodePicker label="From" value={src} onChange={setSrc} />
          <Field label="Relationship" hint="Pick a standard type or type your own (UPPER_SNAKE_CASE)."><Input list="rels" value={rel} onChange={e => setRel(e.target.value.toUpperCase())} />
            <datalist id="rels">{Object.keys(meta.data?.relations ?? {}).map(r => <option key={r} value={r} />)}</datalist></Field>
          <NodePicker label="To" value={tgt} onChange={setTgt} />
        </div>
      )}
    </Dialog>
  )
}

function NodePicker({ label, value, onChange }: { label: string; value: any; onChange: (n: any) => void }) {
  const [q, setQ] = useState('')
  const r = useQuery({ queryKey: ['graph', 'search', q], queryFn: () => api.get('/graph/search', { q }), enabled: q.length > 1 })
  if (value) return <Field label={label}><div className="flex items-center gap-2 rounded-md border border-line px-3 py-2 text-[13px]"><Badge>{value.kind}</Badge><span className="flex-1 truncate">{value.label}</span><button onClick={() => onChange(null)} aria-label="Clear"><X className="size-3.5 text-muted" /></button></div></Field>
  return (
    <Field label={label}>
      <Input value={q} onChange={e => setQ(e.target.value)} placeholder="Search nodes" />
      <ul className="mt-1 max-h-40 overflow-y-auto">{r.data?.map((n: any) => <li key={n.id}><button type="button" onClick={() => onChange(n)} className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-[13px] hover:bg-sunken"><Badge>{n.kind}</Badge>{n.label}</button></li>)}</ul>
    </Field>
  )
}

function ViewSwitch({ view, onChange }: { view: 'runtime' | 'codebase'; onChange: () => void }) {
  return (
    <div className="mb-5 grid grid-cols-2 rounded-lg border border-line bg-raised p-0.5 text-[12px]">
      {(['runtime', 'codebase'] as const).map(v => (
        <button key={v} onClick={() => v !== view && onChange()} className={cx('rounded-md py-1.5 font-medium', v === view ? 'bg-accent-soft text-ink shadow-[inset_0_0_0_1px_rgba(167,139,250,0.35)]' : 'text-muted hover:text-ink')}>
          {v === 'runtime' ? 'Your knowledge' : 'Codebase (dev)'}</button>
      ))}
    </div>
  )
}

function ProjectFilter({ onPick }: { onPick: (nodeId: number) => void }) {
  const q = useQuery({ queryKey: ['graph', 'projects'], queryFn: () => api.get('/graph', { kinds: 'project', limit: 100 }) })
  return (
    <Select className="h-8 text-[12.5px]" defaultValue="" onChange={e => e.target.value && onPick(+e.target.value)} aria-label="Focus a project">
      <option value="">Focus a project…</option>
      {q.data?.nodes.map((n: any) => <option key={n.id} value={n.id}>{n.label}</option>)}
    </Select>
  )
}

const CODE_KINDS = ['file', 'class', 'function', 'module', 'doc', 'concept', 'rationale', 'dependency']

function CodebaseView({ onRuntime }: { onRuntime: () => void }) {
  const [kinds, setKinds] = useState<string[]>(['file', 'class', 'function'])
  const [q, setQ] = useState('')
  const [find, setFind] = useState('')
  const [selected, setSelected] = useState<string | null>(null)
  const qc = useQueryClient()
  const toast = useToast()
  const g = useQuery({ queryKey: ['graph', 'codebase', kinds.join(), q], queryFn: () => api.get('/graph/codebase', { kinds: kinds.join(','), q, limit: 300 }) })
  const update = useMutation({ mutationFn: () => api.post('/system/graphify/update'), onSuccess: r => { toast(`Graphify: ${r.after.nodes} entities, ${r.after.edges} relationships`); qc.invalidateQueries({ queryKey: ['graph'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }) }, onError: (e: Error) => toast(e.message, 'error') })
  const st = g.data?.status
  return (
    <div className="-mt-4 -mb-10 grid h-[calc(100vh-4rem)] md:-mx-8 lg:grid-cols-[250px_1fr_340px]">
      <aside className="hidden overflow-y-auto border-r border-line px-4 py-6 lg:block">
        <ViewSwitch view="codebase" onChange={onRuntime} />
        <h1 className="text-[22px] font-semibold">Codebase graph</h1>
        <p className="mb-4 mt-1 text-[12.5px] text-muted">Built by Graphify from the NEXUS source. {st ? `${st.nodes} entities · ${st.edges} relationships` : ''}</p>
        {st && <div className={cx('mb-4 rounded-lg border px-3 py-2 text-[12px]', st.stale ? 'border-amber/30 bg-amber-soft text-amber' : 'border-ok/25 bg-ok-soft text-ok')}>
          {st.stale ? `${st.changed_count} file(s) changed since the last build` : 'Up to date with the source'}<div className="text-muted">Updated {st.updated_at ? new Date(st.updated_at).toLocaleString() : 'never'}{st.git_hooks ? ' · git hooks on' : ''}</div></div>}
        <Button size="sm" className="mb-5 w-full" loading={update.isPending} onClick={() => update.mutate()}>Update Graphify now</Button>
        <form onSubmit={e => { e.preventDefault(); setQ(find) }} className="relative mb-5"><Search className="absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted" />
          <Input className="h-8 pl-8 text-[12.5px]" placeholder="Filter by name or file" value={find} onChange={e => setFind(e.target.value)} /></form>
        <div className="mb-2 text-[12px] font-medium text-ink-2">Categories</div>
        <ul className="space-y-0.5">{CODE_KINDS.map(k => (
          <li key={k}><button onClick={() => setKinds(x => x.includes(k) ? x.filter(y => y !== k) : [...x, k])}
            className={cx('flex w-full items-center gap-2 rounded px-2 py-1 text-[12.5px] capitalize', kinds.includes(k) ? 'bg-sunken text-ink' : 'text-muted')}>
            <span className="size-2.5 rounded-full" style={{ background: color(k) }} />{k}</button></li>))}</ul>
      </aside>
      <section className="relative min-h-[420px] bg-[radial-gradient(circle_at_1px_1px,#1c1c30_1px,transparent_0)] [background-size:22px_22px]">
        {g.isLoading ? <Loading className="justify-center" /> : g.isError ? <div className="p-6"><ErrorState error={g.error} /></div>
          : !g.data.nodes.length ? <div className="p-10"><EmptyState icon={<Network className="size-7" />} title="No matching code entities">Run “Update Graphify now”, or widen the filters.</EmptyState></div>
          : <Canvas data={g.data} selected={selected} find="" onSelect={setSelected} onExpand={setSelected} />}
      </section>
      <aside className="overflow-y-auto border-l border-line bg-surface">
        {selected ? <CodeNodePanel id={selected} onNavigate={setSelected} /> : <div className="p-6 text-[13px] text-muted"><h2 className="mb-2 text-[17px] font-semibold text-ink">Codebase map</h2>
          Graphify parses the source with tree-sitter (no LLM) and records imports, calls, containment and inheritance. Select a node to see where it lives and what it connects to. Git hooks rebuild the graph after each commit.</div>}
      </aside>
    </div>
  )
}

function CodeNodePanel({ id, onNavigate }: { id: string; onNavigate: (id: string) => void }) {
  const q = useQuery({ queryKey: ['graph', 'codebase', 'node', id], queryFn: () => api.get('/graph/codebase/node', { id }) })
  if (q.isLoading) return <Loading />
  if (q.isError) return <div className="p-5"><ErrorState error={q.error} /></div>
  const { node, relationships } = q.data
  return (
    <div className="p-5">
      <Badge className="mb-1.5" tone="violet"><span className="size-1.5 rounded-full" style={{ background: color(node.kind) }} />{node.kind}</Badge>
      <h2 className="break-words text-[18px] font-semibold">{node.label}</h2>
      {node.source_file && <code className="mt-1 block break-all text-[12px] text-muted">{node.source_file}{node.location ? `:${node.location.replace(/^L/, '')}` : ''}</code>}
      {node.community && <div className="mt-1 text-[12px] text-muted">Community: {node.community}</div>}
      <div className="mb-2 mt-5 text-[12px] font-medium text-ink-2">Relationships · {relationships.length}</div>
      <ul className="space-y-1">{relationships.map((r: any, i: number) => (
        <li key={i} className="flex items-center gap-2 rounded px-1.5 py-1 text-[12.5px] hover:bg-sunken">
          <span className="w-24 shrink-0 font-mono text-[10.5px] text-muted">{r.direction === 'out' ? '→' : '←'} {r.rel}</span>
          <span className="size-2 shrink-0 rounded-full" style={{ background: color(r.node.kind) }} />
          <button className="min-w-0 flex-1 truncate text-left hover:text-accent-ink" onClick={() => onNavigate(r.node.id)}>{r.node.label}</button>
        </li>))}</ul>
    </div>
  )
}
