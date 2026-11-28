import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import cytoscape, { type Core } from 'cytoscape'
import { Activity as ActivityIcon, ArrowRight, ArrowUpRight, Bot, Brain, Check, CheckCircle2, Code2, Crosshair, Database, FolderKanban,
  Infinity as InfinityIcon, Layers, Loader2, Maximize, Minus, MoreHorizontal, Network, Plus, Search, Shield, Sparkles, Workflow, X } from 'lucide-react'
import { api } from '../lib/api'
import { ago, hrefFor, md } from '../lib/format'
import { Badge, Button, cx, ErrorState, Skeleton, useToast } from '../components/ui'
import { Logo, NewMenu } from '../components/Shell'
import { KIND_COLOR } from './Graph'

export default function Home() {
  const q = useQuery({ queryKey: ['dashboard'], queryFn: () => api.get('/system/dashboard'), refetchInterval: 20000 })
  const status = useQuery({ queryKey: ['dashboard', 'status'], queryFn: () => api.get('/system/status'), refetchInterval: 30000 })
  const settings = useQuery({ queryKey: ['settings'], queryFn: () => api.get('/settings') })
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />
  const d = q.data, c = d?.counts
  const hour = new Date().getHours()
  const greet = hour < 12 ? 'morning' : hour < 18 ? 'afternoon' : 'evening'
  const owner = settings.data?.general.owner_name
  const running = d?.agents.filter((a: any) => a.state === 'running').length ?? 0

  return (
    <div className="relative overflow-x-clip">
      <div aria-hidden className="pointer-events-none absolute -top-[1060px] left-[22%] size-[1500px] rounded-full border-b border-[#a78bfa]/45 bg-[radial-gradient(circle_at_50%_100%,rgba(76,29,149,0.55)_0%,rgba(23,15,56,0.6)_28%,rgba(6,6,11,0)_60%)] shadow-[0_40px_120px_-30px_rgba(139,92,246,0.55)]" />
      <div className="relative z-10 space-y-6">
        <section className="grid items-end gap-6 xl:grid-cols-[minmax(0,0.85fr)_minmax(0,1fr)]">
          <div className="pt-4">
            <div className="text-[14px] text-ink-2">{new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })}</div>
            <h1 className="mt-1 text-[52px] font-bold leading-[1.05] tracking-[-0.02em]">Good <span className="text-gradient">{greet}{owner ? `, ${owner}` : ''}.</span></h1>
            <div className="mt-3 text-[16px] text-ink-2">{!c ? <Skeleton className="h-5 w-96" /> : <StateLine c={c} running={running} status={status.data} />}</div>
            <CommandBar />
          </div>
          <div>
            <div className="mb-4 flex justify-end"><NewMenu /></div>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Metric icon={Layers} value={c?.memories} label="Memories" delta={c?.memories_week} to="/memory" />
              <Metric icon={Network} value={c?.graph_nodes} label="Connected items" delta={c?.graph_nodes_week} to="/graph" />
              <Metric icon={FolderKanban} value={c?.projects} label="Projects" delta={c?.projects_week} to="/projects" />
              <Metric icon={CheckCircle2} value={c?.open_tasks} label="Open Tasks" delta={c ? c.tasks_created_week - c.tasks_done_week : undefined} invert to="/tasks" />
            </div>
          </div>
        </section>

        <ReviewQueue review={d?.review} />

        <section className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_460px]">
          {c && !c.memories && !c.projects && !c.documents && !c.decisions ? <StartHere /> : <GraphPreview />}
          <div className="flex flex-col gap-6">
            <ActiveAgents agents={d?.agents} />
            <SystemStatus s={status.data} />
          </div>
        </section>

        <section className="grid gap-6 xl:grid-cols-[minmax(0,0.78fr)_minmax(0,1fr)]">
          <RecentActivity items={d?.recent_activity} />
          <ActiveProjects projects={d?.projects} />
        </section>
      </div>
    </div>
  )
}

function StateLine({ c, running, status }: { c: any; running: number; status: any }) {
  const parts: string[] = []
  if (running) parts.push(`${running} agent${running > 1 ? 's' : ''} working`)
  if (c.pending_review) parts.push(`${c.pending_review} item${c.pending_review > 1 ? 's' : ''} awaiting your review`)
  if (c.overdue_tasks) parts.push(`${c.overdue_tasks} overdue task${c.overdue_tasks > 1 ? 's' : ''}`)
  const ok = status?.database.ok && status?.embeddings.ok !== false
  const empty = !c.memories && !c.projects && !c.documents && !c.decisions
  return <>{status && !ok ? 'Something needs attention: see System Status below.' : empty ? 'Ask a question, or teach NEXUS something it should remember.' : 'NEXUS is up to date with everything you have told it.'}{parts.length > 0 && <span className="text-muted"> {parts.join(' · ')}.</span>}</>
}

function Metric({ icon: Icon, value, label, delta, invert, to }: { icon: typeof Layers; value?: number; label: string; delta?: number; invert?: boolean; to: string }) {
  const up = (delta ?? 0) > 0
  return (
    <Link to={to} className="panel group block px-4 py-4 transition-all hover:-translate-y-0.5 hover:border-[#a78bfa]/40">
      <Icon className="size-6 text-[#a78bfa]" strokeWidth={1.6} />
      <div className="mt-3 flex items-end justify-between gap-2">
        <div>
          <div className="text-[24px] font-semibold leading-none tabular-nums">{value === undefined ? '–' : value.toLocaleString()}</div>
          <div className="mt-1.5 whitespace-nowrap text-[13px] text-ink-2">{label}</div>
        </div>
        {!!delta && <span className={cx('mb-0.5 text-[11.5px] font-medium tabular-nums', up !== !!invert ? 'text-ok' : 'text-bad')} title="Change in the last 7 days">{up ? '↑ +' : '↓ '}{delta}</span>}
      </div>
    </Link>
  )
}

/* ---------------- Command bar with inline answer ---------------- */
function CommandBar() {
  const [text, setText] = useState('')
  const [conv, setConv] = useState<number | null>(null)
  const toast = useToast()
  const qc = useQueryClient()
  const ask = useMutation({
    mutationFn: async (content: string) => {
      const c = await api.post('/ai/conversations', {})
      await api.post(`/ai/conversations/${c.id}/messages`, { content })
      return c.id as number
    },
    onSuccess: id => { setConv(id); setText(''); qc.invalidateQueries({ queryKey: ['conversations'] }) },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <div className="mt-6 max-w-[760px]">
      <form onSubmit={e => { e.preventDefault(); if (text.trim()) ask.mutate(text) }}
        className="flex items-center gap-2 rounded-2xl border border-line-strong/80 bg-surface/90 p-1.5 pl-4 shadow-[0_10px_40px_-20px_rgba(139,92,246,0.6)] backdrop-blur transition-colors focus-within:border-[#a78bfa]/60">
        <Sparkles className="size-5 shrink-0 text-[#a78bfa]" />
        <input value={text} onChange={e => setText(e.target.value)} placeholder="Ask NEXUS anything about your work, projects or knowledge..."
          className="h-11 flex-1 bg-transparent text-[15px] outline-none placeholder:text-muted" aria-label="Ask NEXUS" />
        <button type="submit" disabled={!text.trim() || ask.isPending} aria-label="Ask"
          className="flex size-11 items-center justify-center rounded-xl bg-gradient-to-b from-[#9d71fa] to-[#7c3aed] text-white shadow-[0_6px_20px_-6px_rgba(139,92,246,0.9)] transition-transform enabled:hover:-translate-y-px disabled:opacity-60">
          {ask.isPending ? <Loader2 className="size-5 animate-spin" /> : <ArrowRight className="size-5" />}
        </button>
      </form>
      {conv && <InlineAnswer id={conv} onClose={() => setConv(null)} />}
    </div>
  )
}

function InlineAnswer({ id, onClose }: { id: number; onClose: () => void }) {
  const q = useQuery({ queryKey: ['conversation', id], queryFn: () => api.get(`/ai/conversations/${id}`), refetchInterval: q => (q.state.data?.active_runs?.length ? 1500 : false) })
  const reply = q.data?.messages.find((m: any) => m.role === 'assistant')
  const live = q.data?.active_runs?.[0]
  const run = useQuery({ queryKey: ['run', live?.id], queryFn: () => api.get(`/agents/runs/${live.id}`), enabled: !!live, refetchInterval: 1200 })
  const steps = run.data?.steps ?? []
  const last = steps[steps.length - 1]
  const hits = reply?.run?.context?.hits ?? []
  return (
    <div className="panel mt-3 p-5 animate-rise">
      <div className="mb-2 flex items-center justify-between gap-3">
        <span className="text-[12px] text-muted">{reply?.run ? `${reply.run.provider} · ${reply.run.model}` : 'NEXUS Orchestrator'}</span>
        <span className="flex items-center gap-2">
          <Link to={`/intelligence/${id}`} className="text-[12.5px] text-accent-ink hover:underline">Continue in Intelligence ↗</Link>
          <button aria-label="Close answer" onClick={onClose} className="text-muted hover:text-ink"><X className="size-4" /></button>
        </span>
      </div>
      {!reply ? (
        <div role="status" className="text-[13.5px] text-ink-2">
          <div className="flex items-center gap-2"><Loader2 className="size-4 animate-spin text-[#a78bfa]" />{progressText(last)}<Elapsed /></div>
        </div>
      ) : (
        <>
          <div className={cx('prose-nexus max-h-80 overflow-y-auto text-[14px]', reply.run?.status === 'failed' && 'text-bad')} dangerouslySetInnerHTML={{ __html: md(reply.content) }} />
          {hits.length > 0 && (
            <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-line pt-3">
              <span className="mr-1 text-[12px] text-muted">Sources</span>
              {hits.slice(0, 6).map((h: any) => <Link key={`${h.ref_type}${h.ref_id}`} to={hrefFor(h.ref_type, h.ref_id) ?? '#'}><Badge tone="violet">{h.ref_type} · {h.title.slice(0, 32)}</Badge></Link>)}
            </div>
          )}
        </>
      )}
    </div>
  )
}

/* ---------------- Knowledge graph preview ---------------- */
const CATEGORY: Record<string, { label: string; icon: typeof Bot; color: string }> = {
  agent: { label: 'Agents', icon: Bot, color: '#a78bfa' }, project: { label: 'Projects', icon: FolderKanban, color: '#f5a524' },
  memory: { label: 'Memory', icon: Layers, color: '#22d3ee' }, task: { label: 'Tasks', icon: CheckCircle2, color: '#3b82f6' },
  decision: { label: 'Decisions', icon: Shield, color: '#ec4899' }, document: { label: 'Documents', icon: Database, color: '#34d399' },
}

function GraphPreview() {
  const g = useQuery({ queryKey: ['graph', 'overview', 'home'], queryFn: () => api.get('/graph', { limit: 260 }) })
  const ref = useRef<HTMLDivElement>(null)
  const cy = useRef<Core | null>(null)
  const nav = useNavigate()
  const [menu, setMenu] = useState(false)
  const [labels, setLabels] = useState<{ kind: string; x: number; y: number; n: number }[]>([])
  const [hub, setHub] = useState<{ x: number; y: number; z: number } | null>(null)
  const [hover, setHover] = useState<{ label: string; kind: string; x: number; y: number } | null>(null)

  const data = useMemo(() => {
    if (!g.data) return null
    const nodes = g.data.nodes.filter((n: any) => n.kind !== 'conversation' && n.kind !== 'agent')  // your knowledge only
    const ids = new Set(nodes.map((n: any) => n.id))
    const kinds = [...new Set(nodes.map((n: any) => n.kind))] as string[]
    return { nodes, kinds, edges: g.data.edges.filter((e: any) => ids.has(e.source) && ids.has(e.target)) }
  }, [g.data])

  useEffect(() => {
    if (!data?.nodes.length || !ref.current) return
    // Radial layout: category clusters evenly around the hub, members in a golden-angle spiral.
    const pos = new Map<string, { x: number; y: number }>([['hub', { x: 0, y: 0 }]])
    const kinds = data.kinds.filter(k => CATEGORY[k]).concat(data.kinds.filter(k => !CATEGORY[k]))
    kinds.forEach((k, i) => {
      const a = -Math.PI / 2 + (i * 2 * Math.PI) / kinds.length
      const members = data.nodes.filter((n: any) => n.kind === k)
      const R = 230 + (CATEGORY[k] ? 0 : 90)
      const cx = Math.cos(a) * R * 1.45, cy = Math.sin(a) * R
      pos.set(`cat-${k}`, { x: cx, y: cy })
      members.forEach((n: any, j: number) => {
        const t = j * 2.39996, rr = 10 + 15 * Math.sqrt(j)
        pos.set(String(n.id), { x: cx + Math.cos(t) * rr, y: cy + Math.sin(t) * rr })
      })
    })
    const c = cytoscape({
      container: ref.current, minZoom: 0.3, maxZoom: 2.5, userZoomingEnabled: false, // page scroll wins; zoom via buttons
      style: [
        { selector: 'node', style: { width: 'data(size)', height: 'data(size)', 'background-color': 'data(color)', 'border-width': 0,
          'underlay-color': 'data(color)', 'underlay-opacity': 0.22, 'underlay-padding': 'data(glow)', 'underlay-shape': 'ellipse' } as any },
        { selector: 'node[?hub]', style: { 'background-fill': 'radial-gradient', 'background-gradient-stop-colors': '#c4b5fd #7c3aed #1e1b4b',
          'background-gradient-stop-positions': '0 45 100', 'underlay-color': '#8b5cf6', 'underlay-opacity': 0.25, 'underlay-padding': 26 } as any },
        { selector: 'node[?cat]', style: { opacity: 0 } },
        { selector: 'edge', style: { width: 'data(w)', 'line-color': 'data(color)', opacity: 0.38, 'curve-style': 'haystack' } },
        { selector: 'node.hover', style: { 'underlay-opacity': 0.5 } as any },
      ],
      elements: [
        { data: { id: 'hub', hub: true, size: 110, color: '#8b5cf6', glow: 26 } },
        ...data.kinds.map(k => ({ data: { id: `cat-${k}`, cat: true, size: 4, color: '#000', glow: 0 } })),
        ...data.nodes.map((n: any) => ({ data: { id: String(n.id), label: n.label, kind: n.kind, ref_type: n.ref_type, ref_id: n.ref_id,
          color: CATEGORY[n.kind]?.color ?? KIND_COLOR[n.kind] ?? '#64748b', size: n.ref_type ? 13 + Math.min(16, (n.degree ?? 0) * 1.6) : 8, glow: n.ref_type ? 7 : 3 } })),
        ...data.kinds.map(k => ({ data: { id: `hc-${k}`, source: 'hub', target: `cat-${k}`, color: '#8b5cf6', w: 0 } })),
        ...data.nodes.filter((n: any) => CATEGORY[n.kind]).map((n: any) => ({ data: { id: `ck-${n.id}`, source: `cat-${n.kind}`, target: String(n.id), color: CATEGORY[n.kind].color, w: 0.8 } })),
        ...data.edges.map((e: any) => ({ data: { id: `e${e.id}`, source: String(e.source), target: String(e.target), color: '#a78bfa', w: 0.9 } })),
      ],
      layout: { name: 'preset', positions: (n: any) => pos.get(n.id()) ?? { x: 0, y: 0 }, fit: true, padding: 40 } as any,
    })
    cy.current = c
    const sync = () => {
      const groups = new Map<string, { x: number; y: number; n: number }>()
      c.nodes().forEach(n => {
        const k = n.data('kind')
        if (!k || !CATEGORY[k]) return
        const p = n.renderedPosition(), cur = groups.get(k) ?? { x: 0, y: Infinity, n: 0 }
        groups.set(k, { x: cur.x + p.x, y: Math.min(cur.y, p.y), n: cur.n + 1 })
      })
      setLabels([...groups.entries()].map(([kind, v]) => ({ kind, x: v.x / v.n, y: v.y - 18, n: v.n })))
      const h = c.getElementById('hub').renderedPosition()
      setHub({ x: h.x, y: h.y, z: c.zoom() })
    }
    c.on('render viewport', sync)
    c.on('mouseover', 'node', e => { const n = e.target; if (!n.data('ref_type')) return; n.addClass('hover'); const p = n.renderedPosition(); setHover({ label: n.data('label'), kind: n.data('kind'), x: p.x, y: p.y }) })
    c.on('mouseout', 'node', e => { e.target.removeClass('hover'); setHover(null) })
    c.on('tap', 'node', e => { const n = e.target; const h = hrefFor(n.data('ref_type'), n.data('ref_id')); if (h) nav(h); else if (n.id() === 'hub') nav('/graph') })
    c.fit(undefined, 40)
    sync()
    // The container gets its final size after layout; keep the canvas in step with it.
    const ro = new ResizeObserver(() => { c.resize(); c.fit(undefined, 40); sync() })
    ro.observe(ref.current)
    return () => { ro.disconnect(); c.destroy(); cy.current = null }
  }, [data, nav])

  const zoom = (f: number) => { const c = cy.current; if (c) c.zoom({ level: c.zoom() * f, renderedPosition: { x: c.width() / 2, y: c.height() / 2 } }) }
  return (
    <div className="panel relative flex min-h-[520px] flex-col overflow-hidden">
      <div className="relative z-20 flex items-start justify-between gap-3 px-6 pt-5">
        <div className="flex items-start gap-3">
          <Network className="mt-0.5 size-6 text-ink-2" strokeWidth={1.6} />
          <div><h2 className="text-[17px] font-semibold">Knowledge Graph</h2><p className="text-[13px] text-muted">How your projects, notes, tasks and decisions connect. Click a dot to open it.</p></div>
        </div>
        <div className="relative flex items-center gap-1">
          <Link to="/graph" className="inline-flex h-9 items-center gap-1.5 whitespace-nowrap rounded-lg border border-line bg-raised px-3.5 text-[13px] font-medium hover:border-line-strong">Explore Graph <ArrowUpRight className="size-3.5" /></Link>
          <button aria-label="Graph options" onClick={() => setMenu(m => !m)} className="flex size-9 items-center justify-center rounded-lg text-muted hover:bg-sunken hover:text-ink"><MoreHorizontal className="size-4" /></button>
          {menu && <>
            <div className="fixed inset-0 z-40" onClick={() => setMenu(false)} />
            <div className="absolute right-0 top-10 z-50 w-60 rounded-lg border border-line bg-raised p-1 shadow-[var(--shadow-float)]">
              {[['Open knowledge graph', '/graph'], ['Codebase graph (Graphify)', '/graph?view=codebase']].map(([l, to]) =>
                <button key={to} onClick={() => nav(to)} className="block w-full rounded px-3 py-2 text-left text-[13px] text-ink-2 hover:bg-sunken hover:text-ink">{l}</button>)}
              <button onClick={() => { setMenu(false); g.refetch() }} className="block w-full rounded px-3 py-2 text-left text-[13px] text-ink-2 hover:bg-sunken hover:text-ink">Refresh layout</button>
            </div></>}
        </div>
      </div>
      <div className="relative min-h-[440px] flex-1">
        {g.isLoading ? <div className="flex h-full items-center justify-center text-muted"><Loader2 className="size-5 animate-spin" /></div>
          : !data?.nodes.length ? <div className="flex h-full flex-col items-center justify-center gap-2 p-8 text-center text-[13.5px] text-muted"><Network className="size-8 text-[#a78bfa]" />The graph fills in as you add memories, projects and documents.<Link to="/memory?new=1" className="text-accent-ink hover:underline">Add your first memory</Link></div>
          : <>
            <div ref={ref} className="absolute! inset-0" aria-label="Knowledge graph preview: click a node to open it" />
            {hub && <div className="pointer-events-none absolute z-10" style={{ left: hub.x, top: hub.y, transform: `translate(-50%,-50%) scale(${Math.max(0.4, hub.z)})` }}><Logo className="h-11 w-14 drop-shadow-[0_0_12px_rgba(196,181,253,0.8)]" /></div>}
            {labels.map(l => { const C = CATEGORY[l.kind]; return (
              <Link key={l.kind} to={`/graph?kinds=${l.kind}`} style={{ left: l.x, top: l.y, borderColor: `${C.color}66`, boxShadow: `0 0 18px -6px ${C.color}` }}
                className="absolute z-10 inline-flex -translate-x-1/2 -translate-y-full items-center gap-1.5 whitespace-nowrap rounded-full border bg-[#0b0b14]/85 px-3 py-1 text-[12.5px] font-medium text-ink backdrop-blur hover:bg-[#12121e]">
                <C.icon className="size-3.5" style={{ color: C.color }} />{C.label} <span className="text-muted">({l.n})</span></Link>) })}
            {hover && <div className="pointer-events-none absolute z-20 -translate-x-1/2 translate-y-3 rounded-md border border-line bg-raised px-2 py-1 text-[12px]" style={{ left: hover.x, top: hover.y }}><span className="text-muted">{hover.kind} · </span>{hover.label}</div>}
            <div className="absolute left-5 top-1/2 z-10 flex -translate-y-1/2 flex-col gap-1 rounded-xl border border-line bg-[#0b0b14]/80 p-1 backdrop-blur">
              {([[Crosshair, 'Fit graph', () => cy.current?.fit(undefined, 40)], [Plus, 'Zoom in', () => zoom(1.25)], [Minus, 'Zoom out', () => zoom(0.8)], [Maximize, 'Open full graph', () => nav('/graph')]] as const).map(([I, l, f]) =>
                <button key={l} aria-label={l} title={l} onClick={f} className="flex size-9 items-center justify-center rounded-lg text-ink-2 hover:bg-sunken hover:text-ink"><I className="size-4" /></button>)}
            </div>
          </>}
      </div>
    </div>
  )
}

/* ---------------- Agents ---------------- */
const AGENT_ICON: Record<string, typeof Bot> = { orchestrator: InfinityIcon, research: Search, memory: Layers, coding: Code2, project: FolderKanban,
  planning: Workflow, data: Database, analyst: ActivityIcon, integration: Network, execution: Check, security: Shield }

function ActiveAgents({ agents }: { agents?: any[] }) {
  const total = (a: any) => a.spark.reduce((x: number, y: number) => x + y, 0)
  const sorted = [...(agents ?? [])].sort((a, b) => Number(b.state === 'running') - Number(a.state === 'running') || total(b) - total(a))
  return (
    <div className="panel px-5 py-4">
      <div className="mb-2 flex items-center justify-between"><h2 className="flex items-center gap-2.5 text-[17px] font-semibold"><Bot className="size-5 text-ink-2" strokeWidth={1.6} />Active Agents</h2>
        <Link to="/agents" className="inline-flex items-center gap-1 text-[13px] text-accent-ink hover:underline">Manage <ArrowUpRight className="size-3.5" /></Link></div>
      {!agents ? <Skeleton className="h-48" /> : (
        <ul className="divide-y divide-line/70">
          {sorted.slice(0, 4).map(a => {
            const I = AGENT_ICON[a.slug] ?? Bot
            return (
              <li key={a.id}><Link to={`/agents/${a.id}`} className="flex items-center gap-3 py-2.5">
                <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-[radial-gradient(circle_at_30%_30%,rgba(167,139,250,0.35),rgba(124,58,237,0.12))] ring-1 ring-[#a78bfa]/25"><I className="size-[18px] text-[#c4b5fd]" /></span>
                <span className="min-w-0 flex-1"><span className="block truncate text-[14px] font-medium">{a.name}</span>
                  <span className="block truncate text-[12px] text-muted">{a.current ?? a.role}</span></span>
                <Spark values={a.spark} />
                <span className={cx('w-[72px] rounded-md px-2 py-1 text-center text-[11.5px] font-medium',
                  a.state === 'running' ? 'bg-ok-soft text-ok' : a.state === 'paused' ? 'bg-amber-soft text-amber' : 'bg-white/[0.05] text-ink-2')}>
                  {a.state === 'running' ? 'Running' : a.state === 'paused' ? 'Paused' : 'Idle'}</span>
              </Link></li>
            )
          })}
        </ul>
      )}
    </div>
  )
}

function Spark({ values }: { values: number[] }) {
  const max = Math.max(1, ...values)
  return (
    <span className="flex h-5 items-end gap-[2px]" title={`${values.reduce((a, b) => a + b, 0)} runs in 12 days`} aria-hidden>
      {values.map((v, i) => <span key={i} className="w-[2.5px] rounded-sm bg-[#a78bfa]" style={{ height: `${Math.max(12, (v / max) * 100)}%`, opacity: v ? 0.95 : 0.2 }} />)}
    </span>
  )
}

/* ---------------- System status ---------------- */
function SystemStatus({ s }: { s?: any }) {
  if (!s) return <div className="panel p-5"><Skeleton className="h-40" /></div>
  const provider = s.providers.find((p: any) => p.is_default) ?? s.providers[0]
  const checks = [
    { label: 'Memory', ok: s.database.ok && s.embeddings.ok !== false, detail: s.database.ok ? (s.embeddings.ok === false ? 'Search by meaning offline' : 'Working') : 'Database down' },
    { label: 'Knowledge graph', ok: s.database.ok, detail: s.database.ok ? 'Up to date' : 'Unavailable' },
    { label: 'AI model', ok: provider?.status === 'connected', detail: provider ? provider.name : 'Set one up', to: '/settings?tab=providers' },
    { label: 'Integrations', ok: !s.integrations.total || s.integrations.connected === s.integrations.total, detail: `${s.integrations.connected} Connected`, to: '/connections' },
  ]
  const pct = Math.round((checks.filter(c => c.ok).length / checks.length) * 100)
  const R = 52, C = 2 * Math.PI * R
  return (
    <div className="panel flex-1 px-5 py-4">
      <h2 className="mb-3 flex items-center gap-2.5 text-[17px] font-semibold"><ActivityIcon className="size-5 text-ink-2" strokeWidth={1.6} />System Status</h2>
      <div className="flex items-center gap-5">
        <div className="relative size-[120px] shrink-0">
          <svg viewBox="0 0 132 132" className="size-full -rotate-90">
            <defs><linearGradient id="ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#c084fc" /><stop offset="1" stopColor="#7c3aed" /></linearGradient></defs>
            <circle cx="66" cy="66" r={R} stroke="rgba(255,255,255,0.06)" strokeWidth="9" fill="none" />
            <circle cx="66" cy="66" r={R} stroke="url(#ring)" strokeWidth="9" fill="none" strokeLinecap="round" strokeDasharray={C} strokeDashoffset={C * (1 - pct / 100)} className="transition-all duration-700 drop-shadow-[0_0_6px_rgba(139,92,246,0.8)]" />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center"><span className="text-[26px] font-semibold tabular-nums">{pct}%</span><span className="text-[11px] text-muted">System Health</span></div>
        </div>
        <ul className="min-w-0 flex-1 space-y-2.5">
          {checks.map(c => (
            <li key={c.label} className="flex items-center gap-2 text-[13px]">
              <span className={cx('flex size-4 shrink-0 items-center justify-center rounded-full', c.ok ? 'bg-ok' : 'bg-amber')}>{c.ok ? <Check className="size-3 text-black" strokeWidth={3} /> : <span className="text-[10px] font-bold text-black">!</span>}</span>
              <span className="truncate">{c.label}</span>
              {c.to ? <Link to={c.to} className="ml-auto shrink-0 truncate text-[12px] text-muted hover:text-ink">{c.detail}</Link>
                  : <span className="ml-auto shrink-0 truncate text-[12px] text-muted">{c.detail}</span>}
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}

/* ---------------- Activity + projects ---------------- */
const VERB: Record<string, string> = {
  'system.setup': 'Account created', 'memory.reinforced': 'Memory confirmed again', 'task.due': 'Task due',
  'memory.created': 'Memory added', 'memory.proposed': 'Memory proposed', 'memory.updated': 'Memory updated', 'memory.deleted': 'Memory deleted',
  'memory.merged': 'Memories merged', 'memory.conflict': 'Conflict flagged', 'memory.extracted': 'Memories extracted', 'task.created': 'Task created',
  'task.updated': 'Task updated', 'task.proposed': 'Task proposed', 'decision.recorded': 'Decision saved', 'document.uploaded': 'Document added',
  'project.created': 'Project created', 'agent.run_completed': 'Agent completed', 'agent.run_failed': 'Agent failed', 'agent.run_started': 'Agent started',
  'agent.delegated': 'Delegated', 'graph.linked': 'Graph updated', 'graphify.updated': 'Graphify synchronized', 'workflow.completed': 'Workflow completed',
  'integration.synced': 'Integration synced',
}

function RecentActivity({ items }: { items?: any[] }) {
  return (
    <div className="panel px-6 py-5">
      <div className="mb-4 flex items-center justify-between"><h2 className="flex items-center gap-2.5 text-[17px] font-semibold"><ActivityIcon className="size-5 text-ink-2" strokeWidth={1.6} />Recent Activity</h2>
        <Link to="/activity" className="inline-flex items-center gap-1 text-[13px] text-accent-ink hover:underline">View All <ArrowUpRight className="size-3.5" /></Link></div>
      {!items ? <Skeleton className="h-40" /> : !items.length ? <p className="text-[13px] text-muted">Nothing has happened yet.</p> : (
        <ol className="relative space-y-3.5 before:absolute before:bottom-2 before:left-[4.5px] before:top-2 before:w-px before:bg-[#a78bfa]/30">
          {items.slice(0, 6).map(a => {
            const title = VERB[a.type] ?? a.type.replace(/[._]/g, ' ').replace(/^./, (x: string) => x.toUpperCase())
            const rest = a.summary.replace(/^[^:—]+[:—]\s*/, '')
            const href = hrefFor(a.entity_type, a.entity_id)
            const body = <><span className="font-semibold text-ink">{title}</span><span className="text-ink-2"> — {rest}</span></>
            return (
              <li key={a.id} className="relative flex items-baseline gap-4 pl-6 text-[13.5px]">
                <span className={cx('absolute left-0 top-[6px] size-2.5 rounded-full ring-4 ring-surface', a.level === 'error' ? 'bg-bad' : a.level === 'warn' ? 'bg-amber' : 'bg-[#a78bfa]')} />
                <span className="min-w-0 flex-1 truncate">{href ? <Link to={href} className="hover:underline">{body}</Link> : body}</span>
                <span className="shrink-0 text-[12px] text-muted">{ago(a.created_at)}</span>
              </li>
            )
          })}
        </ol>
      )}
    </div>
  )
}

const PROJECT_ICONS = [Layers, Bot, Database, Brain, Network, FolderKanban]

function ActiveProjects({ projects }: { projects?: any[] }) {
  return (
    <div className="panel px-6 py-5">
      <div className="mb-4 flex items-center justify-between"><h2 className="flex items-center gap-2.5 text-[17px] font-semibold"><FolderKanban className="size-5 text-ink-2" strokeWidth={1.6} />Active Projects</h2>
        <Link to="/projects" className="inline-flex items-center gap-1 text-[13px] text-accent-ink hover:underline">All Projects <ArrowUpRight className="size-3.5" /></Link></div>
      {!projects ? <Skeleton className="h-36" /> : !projects.length ? (
        <Link to="/projects?new=1" className="flex h-36 flex-col items-center justify-center gap-1 rounded-xl border border-dashed border-line-strong text-[13.5px] text-muted hover:text-ink"><Plus className="size-5 text-[#a78bfa]" />Create your first project</Link>
      ) : (
        <div className="grid gap-4 md:grid-cols-3">
          {projects.slice(0, 3).map((p, i) => {
            const I = PROJECT_ICONS[p.id % PROJECT_ICONS.length]
            return (
              <Link key={p.id} to={`/projects/${p.id}`}
                className={cx('group flex flex-col rounded-xl border p-4 transition-all hover:-translate-y-0.5',
                  i === 0 ? 'border-[#a78bfa]/60 bg-gradient-to-b from-[#7c3aed]/25 to-[#7c3aed]/5 shadow-[0_0_30px_-10px_rgba(139,92,246,0.7)]' : 'border-line bg-raised/60 hover:border-line-strong')}>
                <div className="flex items-start justify-between"><I className="size-7 text-[#c4b5fd]" strokeWidth={1.5} /><span className="text-[14px] font-semibold tabular-nums">{p.stats.progress}%</span></div>
                <div className="mt-3 truncate text-[15.5px] font-semibold">{p.name}</div>
                <div className="mb-4 line-clamp-1 text-[12.5px] text-ink-2">{p.description || `${p.stats.open} open tasks`}</div>
                <div className="mt-auto h-1.5 overflow-hidden rounded-full bg-white/[0.07]"><div className="h-full rounded-full bg-gradient-to-r from-[#7c3aed] to-[#c084fc]" style={{ width: `${p.stats.progress}%` }} /></div>
              </Link>
            )
          })}
        </div>
      )}
    </div>
  )
}

function ReviewQueue({ review }: { review?: any }) {
  const qc = useQueryClient()
  const toast = useToast()
  const act = useMutation({ mutationFn: ({ path }: { path: string; msg: string }) => api.post(path), onSuccess: (_d, v) => { toast(v.msg); qc.invalidateQueries() }, onError: (e: Error) => toast(e.message, 'error') })
  const sec = useMutation({ mutationFn: (id: number) => api.post(`/approvals/${id}/review`), onSuccess: () => toast('Security Agent is reviewing this action') })
  if (!review) return null
  const items: any[] = [
    ...review.approvals.map((a: any) => ({ key: `a${a.id}`, kind: 'Approval needed', title: a.title, sub: `${a.requested_by} · ${ago(a.created_at)}`, approve: `/approvals/${a.id}/approve`, reject: `/approvals/${a.id}/reject`, approval: a.id })),
    ...review.tasks.map((t: any) => ({ key: `t${t.id}`, kind: 'Proposed task', title: t.title, sub: `${t.created_by} · ${t.priority}`, approve: `/tasks/${t.id}/approve`, reject: `/tasks/${t.id}/reject`, href: hrefFor('task', t.id) })),
    ...review.memories.map((m: any) => ({ key: `m${m.id}`, kind: m.status === 'needs_review' ? 'Memory conflict' : 'Proposed memory', title: m.title, sub: `${m.created_by} · ${m.content.slice(0, 80)}`,
      approve: `/memory/${m.id}/approve`, reject: m.status === 'proposed' ? `/memory/${m.id}/reject` : null, href: hrefFor('memory', m.id) })),
  ]
  if (!items.length) return null
  return (
    <div className="panel border-[#a78bfa]/35 px-5 py-3">
      <div className="mb-1 flex items-center gap-2 text-[14px] font-semibold">Waiting for you <Badge tone="violet">{items.length}</Badge></div>
      <ul className="divide-y divide-line/70">
        {items.slice(0, 5).map(it => (
          <li key={it.key} className="flex flex-wrap items-center gap-3 py-2">
            <span className="w-32 shrink-0 text-[12px] font-medium text-accent-ink">{it.kind}</span>
            <span className="min-w-0 flex-1 truncate text-[13.5px]">{it.href ? <Link to={it.href} className="hover:underline">{it.title}</Link> : it.title}<span className="ml-2 text-[12px] text-muted">{it.sub}</span></span>
            {it.approval && <Button size="sm" variant="ghost" icon={<Shield className="size-3.5" />} onClick={() => sec.mutate(it.approval)}>Security review</Button>}
            {it.reject && <Button size="sm" variant="ghost" onClick={() => act.mutate({ path: it.reject, msg: 'Rejected' })}>Reject</Button>}
            <Button size="sm" variant="primary" onClick={() => act.mutate({ path: it.approve, msg: 'Approved' })}>Approve</Button>
          </li>
        ))}
      </ul>
    </div>
  )
}

/** Plain-language progress for an agent run's latest step. */
export function progressText(last: any): string {
  if (!last) return 'Looking through what NEXUS knows…'
  if (last.type === 'context') return last.hits ? `Found ${last.hits} related item${last.hits > 1 ? 's' : ''} in your knowledge · writing an answer…` : 'Nothing related saved yet · answering from general knowledge…'
  if (last.type === 'tool') return `Checked ${String(last.name).replace(/_/g, ' ')}…`
  return 'Writing the answer…'
}

/** Seconds since mount, with an honest hint once a local model is slow. */
export function Elapsed() {
  const [s, setS] = useState(0)
  useEffect(() => { const t = setInterval(() => setS(x => x + 1), 1000); return () => clearInterval(t) }, [])
  return <span className="text-muted">{s}s{s >= 15 ? ' · local AI models can take a minute, especially for the first question' : ''}</span>
}

function StartHere() {
  const steps: [string, string, string, string, typeof Sparkles][] = [
    ['1', 'Ask a question', 'Type in the box above. NEXUS answers and shows which of your notes it used.', '/intelligence', Sparkles],
    ['2', 'Teach NEXUS something', 'Save a fact, preference or decision. Every future answer can use it.', '/memory?new=1', Brain],
    ['3', 'Start a project', 'Group tasks, notes, documents and decisions so NEXUS knows the context.', '/projects?new=1', FolderKanban],
  ]
  return (
    <div className="panel flex flex-col justify-center p-8">
      <div className="mb-1 text-[11.5px] font-medium uppercase tracking-[0.12em] text-accent-ink">Start here</div>
      <h2 className="text-[22px] font-semibold">NEXUS remembers your work, so you never have to explain it twice.</h2>
      <p className="mt-2 max-w-2xl text-[14px] text-ink-2">Tell it things once. Ask about them any time. The more you add, the more useful its answers get, and every answer shows its sources.</p>
      <ol className="mt-6 grid gap-3 md:grid-cols-3">
        {steps.map(([n, title, body, to, Icon]) => (
          <li key={n}><Link to={to} className="flex h-full flex-col rounded-xl border border-line bg-raised/60 p-4 transition-colors hover:border-[#a78bfa]/50">
            <span className="mb-3 flex items-center gap-2 text-[12px] text-muted"><span className="flex size-6 items-center justify-center rounded-full bg-accent-soft font-semibold text-accent-ink">{n}</span><Icon className="size-4 text-[#a78bfa]" /></span>
            <span className="text-[15px] font-semibold">{title}</span>
            <span className="mt-1 text-[13px] text-ink-2">{body}</span>
          </Link></li>
        ))}
      </ol>
    </div>
  )
}
