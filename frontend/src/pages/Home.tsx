import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity as ActivityIcon, ArrowRight, ArrowUpRight, Bot, Brain, CheckCircle2, Crosshair, Database, FolderKanban,
  Layers, Loader2, Maximize, Minus, MoreHorizontal, Network, Plus, Shield, Sparkles, X } from 'lucide-react'
import { api } from '../lib/api'
import { ago, hrefFor, md } from '../lib/format'
import { ownerColors, rgba } from '../lib/projectColor'
import { Badge, Button, cx, ErrorState, Skeleton, useToast } from '../components/ui'
import { NewMenu } from '../components/Shell'
import { ActionCentre, BriefingPanel } from '../components/Intel'
import { HandoverNotice, Hologram, VoiceStatus } from '../components/Hud'
import { hudAccent, identity, isRosterAgent, summonTarget } from '../lib/agentIdentity'
import { useSummoning } from '../lib/useSummoning'

export default function Home() {
  const q = useQuery({ queryKey: ['dashboard'], queryFn: () => api.get('/system/dashboard'), refetchInterval: 20000 })
  const status = useQuery({ queryKey: ['dashboard', 'status'], queryFn: () => api.get('/system/status'), refetchInterval: 30000 })
  const settings = useQuery({ queryKey: ['settings'], queryFn: () => api.get('/settings') })
  const d = q.data
  const c = d?.counts
  const owner = settings.data?.general?.owner_name

  return (
    <div className="hud space-y-4" style={hudAccent('orchestrator')}>
      <header className="hud-header">
        <div>
          <div className="hud-label">J.A.R.V.I.S. / NEXUS Intelligence Core</div>
          <h1>Command Centre</h1>
          {owner && <p className="text-sm text-ink-2">Welcome, {owner}.</p>}
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs text-ink-2">{new Date().toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' })}</span>
          <NewMenu />
        </div>
      </header>
      <HandoverNotice />

      <div className="hud-console">
        <section className="hud-core-column" aria-label="J.A.R.V.I.S. intelligence core">
          <Hologram />
        </section>
        <div className="hud-left space-y-3">
          <SystemStatus s={status.data} checkedAt={status.dataUpdatedAt} error={status.isError} />
          <AgentNetworkPreview agents={d?.agents} unavailable={q.isError} />
        </div>
        <div className="hud-right space-y-3">
          <ActiveProjects projects={d?.projects} unavailable={q.isError} />
          <BriefingPanel kinds={['daily']} />
        </div>
        <section className="hud-command-column" aria-label="Command">
          <CommandBar />
          <div className="mt-2 flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
            <VoiceStatus />
            <div className="flex flex-wrap gap-2">
              <Link className="hud-shortcut" to="/agents">Summon agent</Link>
              <Link className="hud-shortcut" to="/operations">Live Operations</Link>
              <Link className="hud-shortcut" to="/intelligence">Conversations</Link>
            </div>
          </div>
        </section>
      </div>

      {q.isError && <ErrorState error={q.error} retry={() => q.refetch()} />}
      {q.isError && d && <p role="status" className="text-sm text-amber">Dashboard records below are from the last successful refresh.</p>}
      {d && <>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Metric icon={Layers} value={c.memories} label="Memories" delta={c.memories_week} to="/memory" />
          <Metric icon={Network} value={c.graph_nodes} label="Connected items" delta={c.graph_nodes_week} to="/graph" />
          <Metric icon={FolderKanban} value={c.projects} label="Projects" delta={c.projects_week} to="/projects" />
          <Metric icon={CheckCircle2} value={c.open_tasks} label="Open tasks" to="/tasks" />
        </div>
        <ReviewQueue review={d.review} />
        <div className="grid gap-4 xl:grid-cols-2">
          <RecentActivity items={d.recent_activity} />
          <section className="panel p-5">
            <h2 className="mb-3 text-[17px]">Recent conversations</h2>
            {d.sessions.length === 0 ? <p className="text-sm text-muted">No conversations yet.</p> :
              <ul className="divide-y divide-line">
                {d.sessions.map((session: { id: number; title: string; updated_at: string }) => (
                  <li key={session.id}><Link to={`/intelligence/${session.id}`} className="flex justify-between gap-3 py-2 hover:underline">
                    <span className="min-w-0 truncate">{session.title}</span><span className="shrink-0 text-xs text-muted">{ago(session.updated_at)}</span>
                  </Link></li>
                ))}
              </ul>}
          </section>
        </div>
        <details>
          <summary className="hud-shortcut cursor-pointer">Knowledge graph preview</summary>
          <div className="mt-3">{!c.memories && !c.projects && !c.documents && !c.decisions ? <StartHere /> : <GraphPreview />}</div>
        </details>
      </>}
      <ActionCentre title="Needs attention" limit={5} empty={false} exclude={['approval', 'memories:', 'tasks:proposed']} />
    </div>
  )
}

function Metric({ icon: Icon, value, label, delta, invert, to }: { icon: typeof Layers; value?: number; label: string; delta?: number; invert?: boolean; to: string }) {
  const up = (delta ?? 0) > 0
  return (
    <Link to={to} className="panel group block px-4 py-4 transition-all hover:-translate-y-0.5 hover:border-[#f5a524]/40">
      <div className="flex items-start justify-between gap-2">
        <Icon className="size-6 text-[#f5b94f]" strokeWidth={1.6} />
        {!!delta && <span className={cx('whitespace-nowrap text-[11.5px] font-medium tabular-nums', up !== !!invert ? 'text-ok' : 'text-bad')} title="Change in the last 7 days">{up ? '↑ +' : '↓ '}{delta}</span>}
      </div>
      <div className="mt-3 text-[24px] font-semibold leading-none tabular-nums">{value === undefined ? '–' : value.toLocaleString()}</div>
      <div className="mt-1.5 truncate text-[13px] text-ink-2">{label}</div>
    </Link>
  )
}

/* ---------------- Command bar with inline answer ---------------- */
export function CommandBar({ agent, disabled = false }: { agent?: { id: number; name: string; slug: string }; disabled?: boolean }) {
  const [text, setText] = useState('')
  const [session, setSession] = useState<number | null>(null)
  const summon = useSummoning(agent?.slug)
  const name = agent?.name ?? 'J.A.R.V.I.S.'
  const [conv, setConv] = useState<number | null>(null)
  const toast = useToast()
  const qc = useQueryClient()
  const ask = useMutation({
    mutationFn: async (content: string) => {
      let id = session
      if (id === null) {
        const created = await api.post<{ id: number }>('/ai/conversations', { agent_id: agent?.id })
        id = created.id
        setSession(id)
        qc.invalidateQueries({ queryKey: ['conversations'] })
      }
      await api.post(`/ai/conversations/${id}/messages`, { content })
      return id
    },
    onSuccess: id => { setConv(id); setSession(null); setText(''); qc.invalidateQueries({ queryKey: ['conversations'] }) },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <div>
      <form className="hud-command" onSubmit={e => {
        e.preventDefault()
        if (!text.trim() || ask.isPending || summon.busy) return
        if (!summon.handle(text)) {
          summon.reset()
          if (!disabled) ask.mutate(text.trim())
        }
      }}>
        <Sparkles aria-hidden="true" className="hud-accent size-5 shrink-0" />
        <input value={text} onChange={e => { setText(e.target.value); if (summon.error) summon.reset() }} maxLength={20000} placeholder={disabled ? 'Summon another agent…' : `Ask ${name} or summon an agent…`}
          className="h-11 min-w-0 flex-1 bg-transparent text-[15px] outline-none placeholder:text-muted" aria-label={`Command for ${name}`} />
        <button type="submit" disabled={!text.trim() || ask.isPending || summon.busy || (disabled && !summonTarget(text))} aria-label="Send command">
          {ask.isPending || summon.busy ? <Loader2 className="size-5 animate-spin" /> : <ArrowRight className="size-5" />}
        </button>
      </form>
      {disabled && <p className="mt-2 text-xs text-muted">Agent is unavailable for new requests. You can still summon another agent.</p>}
      {summon.error && <p className="mt-2 text-sm text-amber" role="alert">{summon.error}</p>}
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
        <span className="text-[12px] text-muted">{reply?.run ? `${reply.run.provider} · ${reply.run.model}` : 'J.A.R.V.I.S.'}</span>
        <span className="flex items-center gap-2">
          <Link to={`/intelligence/${id}`} className="text-[12.5px] text-accent-ink hover:underline">Continue in Intelligence ↗</Link>
          <button aria-label="Close answer" onClick={onClose} className="text-muted hover:text-ink"><X className="size-4" /></button>
        </span>
      </div>
      {q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !reply ? (
        <div role="status" className="text-[13.5px] text-ink-2">
        <div className="flex items-center gap-2"><Loader2 className="size-4 animate-spin text-[#f5b94f]" />{progressText(last)}<Elapsed /></div>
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

/* ---------------- Knowledge graph preview (3D) ---------------- */
// Projects use their stored project colors; linked knowledge nodes use a warm J.A.R.V.I.S. palette.
const CATEGORY: Record<string, { label: string; color: string }> = {
  project: { label: 'Projects', color: '#ffc247' }, memory: { label: 'Memory', color: '#f5a524' }, task: { label: 'Tasks', color: '#ffdc82' },
  decision: { label: 'Decisions', color: '#d97808' }, document: { label: 'Documents', color: '#ffe7ad' },
}
type Pt = { x: number; y: number; z: number; color: string; a: number; node?: any; core?: boolean }

// Seeded random numbers, so every load draws the same clouds.
function seeded(seed: number) {
  return () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
}

/** What the home graph draws: your knowledge only (topics live on the full graph page). Loose items are left out,
 *  but every project is always shown, even one with nothing linked to it yet. */
export function previewGraph(g: { nodes: any[]; edges: any[] }) {
  const all = g.nodes.filter(n => CATEGORY[n.kind])
  const ids = new Set(all.map(n => n.id))
  const edges = g.edges.filter(e => ids.has(e.source) && ids.has(e.target))
  const linked = new Set(edges.flatMap(e => [e.source, e.target]))
  return { nodes: all.filter(n => n.kind === 'project' || linked.has(n.id)), edges }
}

export function buildScene(nodes: any[], edges: any[]) {
  const tint = ownerColors(nodes, edges)
  const nb = new Map<number, number[]>()
  edges.forEach(e => { nb.set(e.source, [...(nb.get(e.source) ?? []), e.target]); nb.set(e.target, [...(nb.get(e.target) ?? []), e.source]) })
  const projects = nodes.filter(n => n.kind === 'project')
  const centre = new Map<number, number[]>()
  projects.forEach((p, i) => {  // Fibonacci sphere: cores spread evenly in 3D
    const y = projects.length === 1 ? 0 : 1 - (2 * (i + 0.5)) / projects.length, r = Math.sqrt(1 - y * y), t = i * 2.39996
    centre.set(p.id, projects.length === 1 ? [0, 0, 0] : [Math.cos(t) * r, y * 0.75, Math.sin(t) * r])
  })
  const owners = (id: number) => {
    const direct = (nb.get(id) ?? []).filter(x => centre.has(x))
    return direct.length ? direct : [...new Set((nb.get(id) ?? []).flatMap(x => (nb.get(x) ?? []).filter(y => centre.has(y))))]
  }
  const pts: Pt[] = [], at = new Map<number, Pt>()
  projects.forEach(p => { const [x, y, z] = centre.get(p.id)!; const q = { x, y, z, color: tint.get(p.id) ?? CATEGORY.project.color, a: 1, node: p, core: true }; pts.push(q); at.set(p.id, q) })
  nodes.forEach(n => {
    if (n.kind === 'project') return
    const r = seeded(n.id), g = () => Math.sqrt(-2 * Math.log(r() + 1e-9)) * Math.cos(2 * Math.PI * r())
    const cs = owners(n.id).map(o => centre.get(o)!)
    const base = cs.length ? [0, 1, 2].map(i => cs.reduce((s, c) => s + c[i], 0) / cs.length) : [0, 0, 0]
    const spread = cs.length === 1 ? 0.17 : cs.length ? 0.07 : 0.3  // shared items sit between their projects
    const q: Pt = { x: base[0] + g() * spread, y: base[1] + g() * spread, z: base[2] + g() * spread, color: tint.get(n.id) ?? CATEGORY[n.kind]?.color ?? '#c084fc', a: 1, node: n }
    pts.push(q); at.set(n.id, q)
    for (let k = 0; k < 18; k++) pts.push({ x: q.x + g() * 0.055, y: q.y + g() * 0.055, z: q.z + g() * 0.055, color: q.color, a: 0.4 })  // dust that makes the cloud
  })
  const links = edges.map(e => [at.get(e.source), at.get(e.target)]).filter((l): l is [Pt, Pt] => !!l[0] && !!l[1])
  return { pts, links }
}

function GraphPreview() {
  const g = useQuery({ queryKey: ['graph', 'overview', 'home'], queryFn: () => api.get('/graph', { limit: 260, kinds: 'project,memory,task,decision,document' }) })
  const canvas = useRef<HTMLCanvasElement>(null)
  const view = useRef({ yaw: 0.6, pitch: 0.35, zoom: 1, drag: null as null | { x: number; y: number; moved: number } })
  const hits = useRef<{ x: number; y: number; node: any }[]>([])
  const nav = useNavigate()
  const [menu, setMenu] = useState(false)
  const [hover, setHover] = useState<{ label: string; kind: string; x: number; y: number } | null>(null)

  const data = useMemo(() => {
    if (!g.data) return null
    const { nodes, edges } = previewGraph(g.data)
    const kinds = Object.keys(CATEGORY).filter(k => nodes.some((n: any) => n.kind === k))
    return { nodes, kinds, edges, scene: buildScene(nodes, edges) }
  }, [g.data])

  useEffect(() => {
    const cv = canvas.current
    if (!data?.nodes.length || !cv) return
    const ctx = cv.getContext('2d')!
    let w = 0, h = 0, raf = 0
    const resize = () => {
      const r = cv.getBoundingClientRect(); w = r.width; h = r.height
      cv.width = w * devicePixelRatio; cv.height = h * devicePixelRatio; ctx.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0)
    }
    const ro = new ResizeObserver(resize); ro.observe(cv); resize()
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches
    const project = (p: { x: number; y: number; z: number }) => {
      const v = view.current, cy = Math.cos(v.yaw), sy = Math.sin(v.yaw), cp = Math.cos(v.pitch), sp = Math.sin(v.pitch)
      const x1 = p.x * cy - p.z * sy, z1 = p.x * sy + p.z * cy, y1 = p.y * cp - z1 * sp, z2 = p.y * sp + z1 * cp
      const k = 3.2 / (3.2 + z2), s = Math.min(w * 0.42, h * 0.5) * v.zoom
      return { x: w / 2 + x1 * k * s, y: h / 2 - y1 * k * s, k, z: z2 }
    }
    const line = (a: { x: number; y: number }, b: { x: number; y: number }) => { ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke() }
    const frame = () => {
      const v = view.current
      if (!still && !v.drag) v.yaw += 0.0018
      ctx.clearRect(0, 0, w, h)
      ctx.globalCompositeOperation = 'lighter'
      for (const [a, b] of data.scene.links) {
        const A = project(a), B = project(b)
        ctx.globalAlpha = 0.09 + 0.07 * Math.min(A.k, B.k); ctx.strokeStyle = (a.core ? a.color : b.color); line(A, B)
      }
      const drawn = data.scene.pts.map(p => ({ p, ...project(p) })).sort((a, b) => b.z - a.z)
      const hit: typeof hits.current = []
      for (const q of drawn) {
        const depth = Math.max(0.3, Math.min(1, 1.05 - q.z * 0.4))
        ctx.fillStyle = q.p.color
        if (q.p.core) {
          const r = 30 * q.k, grad = ctx.createRadialGradient(q.x, q.y, 0, q.x, q.y, r)
          grad.addColorStop(0, rgba(q.p.color, 0.55)); grad.addColorStop(1, rgba(q.p.color, 0))
          ctx.globalAlpha = depth; ctx.fillStyle = grad; ctx.beginPath(); ctx.arc(q.x, q.y, r, 0, 7); ctx.fill()
          ctx.fillStyle = '#ffffff'; ctx.beginPath(); ctx.arc(q.x, q.y, 6 * q.k, 0, 7); ctx.fill()
          hit.push({ x: q.x, y: q.y, node: q.p.node })
        } else if (q.p.node) {
          ctx.globalAlpha = 0.12 * depth; ctx.beginPath(); ctx.arc(q.x, q.y, 6 * q.k, 0, 7); ctx.fill()
          ctx.globalAlpha = depth; ctx.beginPath(); ctx.arc(q.x, q.y, 2.1 * q.k, 0, 7); ctx.fill()
          hit.push({ x: q.x, y: q.y, node: q.p.node })
        } else {
          ctx.globalAlpha = q.p.a * depth; ctx.fillRect(q.x, q.y, 1.4 * q.k, 1.4 * q.k)
        }
      }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 0.9; ctx.fillStyle = '#ecfeff'; ctx.textAlign = 'center'
      ctx.font = '600 12px Inter, system-ui, sans-serif'; ctx.shadowColor = '#06060b'; ctx.shadowBlur = 6
      for (const q of drawn) if (q.p.core) ctx.fillText(q.p.node.label.length > 24 ? q.p.node.label.slice(0, 23) + '…' : q.p.node.label, q.x, q.y + 34 * q.k + 4)
      ctx.shadowBlur = 0
      hits.current = hit
      raf = requestAnimationFrame(frame)
    }
    frame()
    return () => { cancelAnimationFrame(raf); ro.disconnect() }
  }, [data])

  const nearest = (e: React.PointerEvent) => {
    const r = canvas.current!.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top
    let best: { x: number; y: number; node: any } | null = null, d = 12
    for (const h of hits.current) { const dd = Math.hypot(h.x - x, h.y - y); if (dd < d) { d = dd; best = h } }
    return best
  }
  const pointer = {
    onPointerDown: (e: React.PointerEvent) => { view.current.drag = { x: e.clientX, y: e.clientY, moved: 0 }; e.currentTarget.setPointerCapture(e.pointerId) },
    onPointerMove: (e: React.PointerEvent) => {
      const v = view.current
      if (v.drag) {
        const dx = e.clientX - v.drag.x, dy = e.clientY - v.drag.y
        v.yaw += dx * 0.008; v.pitch = Math.max(-1.2, Math.min(1.2, v.pitch + dy * 0.006))
        v.drag = { x: e.clientX, y: e.clientY, moved: v.drag.moved + Math.abs(dx) + Math.abs(dy) }; setHover(null); return
      }
      const h = nearest(e)
      ;(e.currentTarget as HTMLElement).style.cursor = h ? 'pointer' : 'grab'
      setHover(h ? { label: h.node.label, kind: h.node.kind, x: h.x, y: h.y } : null)
    },
    onPointerUp: (e: React.PointerEvent) => {
      const moved = view.current.drag?.moved ?? 0
      view.current.drag = null
      const h = moved < 5 && nearest(e), href = h && hrefFor(h.node.ref_type, h.node.ref_id)
      if (href) nav(href)
    },
    onPointerLeave: () => setHover(null),
  }
  const zoom = (f: number) => { view.current.zoom = Math.max(0.5, Math.min(3, view.current.zoom * f)) }
  return (
    <div className="panel relative flex min-h-[520px] flex-col overflow-hidden border-[#f5a524]/25 lg:min-h-[680px]">
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_50%_58%,rgba(217,120,8,0.17),transparent_52%)]" />
      <div className="relative z-20 flex flex-wrap items-start justify-between gap-3 px-5 pt-5 md:px-6">
        <div className="flex min-w-[15rem] flex-1 items-start gap-3">
          <Network className="mt-0.5 size-6 shrink-0 text-ink-2" strokeWidth={1.6} />
          <div><h2 className="text-[17px] font-semibold">NEXUS Intelligence Core</h2><p className="text-[13px] text-muted">Your live project, memory, task and decision network. Drag to turn it, click a dot to open it.</p>
            {data && <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
              {data.nodes.filter((n: any) => n.kind === 'project').map((p: any) => (
                <Link key={p.id} to={`/projects/${p.ref_id}`} className="inline-flex max-w-[190px] items-center gap-1.5 text-[12px] text-ink-2 hover:text-ink" title={p.label}>
                  <span className="size-2 shrink-0 rounded-full" style={{ background: p.props?.color ?? CATEGORY.project.color, boxShadow: `0 0 6px ${p.props?.color ?? CATEGORY.project.color}` }} /><span className="truncate">{p.label}</span></Link>))}
              {data.kinds.filter(k => k !== 'project').map(k => (
                <Link key={k} to={`/graph?kinds=${k}`} className="inline-flex items-center gap-1.5 whitespace-nowrap text-[12px] text-muted hover:text-ink">
                  {CATEGORY[k].label} <span>{data.nodes.filter((n: any) => n.kind === k).length}</span></Link>))}
            </div>}</div>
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
      <div className="relative min-h-[440px] flex-1 lg:min-h-[560px]">
        {g.isLoading ? <div className="flex h-full items-center justify-center text-muted"><Loader2 className="size-5 animate-spin" /></div>
          : !data?.nodes.length ? <div className="flex h-full flex-col items-center justify-center gap-2 p-8 text-center text-[13.5px] text-muted"><Network className="size-8 text-[#f5b94f]" />The graph fills in as you add memories, projects and documents.<Link to="/memory?new=1" className="text-[#f5b94f] hover:underline">Add your first memory</Link></div>
          : <>
            <canvas ref={canvas} {...pointer} className="absolute inset-0 size-full touch-none" role="img" aria-label="3D knowledge graph preview: drag to turn it, click a dot to open it" />
            {hover && <div className="pointer-events-none absolute z-20 -translate-x-1/2 translate-y-3 rounded-md border border-line bg-raised px-2 py-1 text-[12px]" style={{ left: hover.x, top: hover.y }}><span className="text-muted">{hover.kind} · </span>{hover.label}</div>}
            <div className="absolute left-5 top-1/2 z-10 flex -translate-y-1/2 flex-col gap-1 rounded-xl border border-[#f5a524]/20 bg-[#0b0b14]/80 p-1 backdrop-blur">
              {([[Crosshair, 'Reset view', () => { view.current.zoom = 1; view.current.pitch = 0.35 }], [Plus, 'Zoom in', () => zoom(1.25)], [Minus, 'Zoom out', () => zoom(0.8)], [Maximize, 'Open full graph', () => nav('/graph')]] as const).map(([I, l, f]) =>
                <button key={l} aria-label={l} title={l} onClick={f} className="flex size-9 items-center justify-center rounded-lg text-ink-2 hover:bg-sunken hover:text-ink"><I className="size-4" /></button>)}
            </div>
          </>}
      </div>
    </div>
  )
}

/* ---------------- Agents ---------------- */
type NetworkAgent = { id: number; name: string; slug: string; state: string }

function AgentNetworkPreview({ agents, unavailable }: { agents?: NetworkAgent[]; unavailable: boolean }) {
  const roster = agents?.filter(isRosterAgent) ?? []
  return (
    <section className="panel px-4 py-4">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="text-[15px]">Agent Network</h2>
        <Link to="/agent-network" className="text-xs text-ink-2 hover:underline">View network ↗</Link>
      </div>
      {unavailable && <p className="mb-2 text-xs text-amber">{agents ? 'Last known roster' : 'Agent registry unavailable'}</p>}
      {!agents && !unavailable && <Skeleton className="h-32" />}
      {agents && !roster.length && <p className="text-sm text-muted">No runtime agents registered.</p>}
      <ul className="grid grid-cols-2 gap-2">
        {roster.map(agent => {
          const { Icon, name, color } = identity(agent.slug)
          return (
            <li key={agent.id} className="min-w-0"><Link to={`/agents/${agent.id}`} aria-label={agent.name}
              className="flex min-h-11 items-center gap-2 rounded-md border border-line px-2 text-xs font-medium hover:border-line-strong">
              <Icon aria-hidden="true" className="size-4 shrink-0" style={{ color }} />
              <span className="min-w-0 truncate">{name}</span>
            </Link></li>
          )
        })}
      </ul>
    </section>
  )
}

function SystemStatus({ s, checkedAt, error }: { s?: any; checkedAt: number; error: boolean }) {
  const provider = s?.providers.find((p: any) => p.is_default) ?? s?.providers[0]
  const checks = s && [
    ['NEXUS database', s.database.ok ? 'Reachable' : 'Unavailable'],
    ['Semantic search', s.embeddings.ok === true ? 'Available' : s.embeddings.ok === false ? 'Unavailable' : 'Unknown'],
    ['AI provider', provider ? `${provider.name} · ${provider.status}` : 'Unconfigured'],
    ['Integrations', `${s.integrations.connected} of ${s.integrations.total} connected`],
    ['Agent execution', typeof s.emergency_stop !== 'boolean' ? 'Unknown' : s.emergency_stop ? 'Stopped' : 'Enabled'],
  ]
  return (
    <section className="panel px-4 py-4">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-[15px]"><ActivityIcon aria-hidden="true" className="size-4" />System status</h2>
        <Link to="/system-intelligence" className="text-xs text-ink-2 hover:underline">Details ↗</Link>
      </div>
      {!s && !error && <Skeleton className="h-24" />}
      {error && <p className="text-sm text-amber">{s ? 'Refresh failed · last known checks' : 'System checks unavailable'}</p>}
      {checks && <dl className="divide-y divide-line">
        {checks.map(([label, detail]: [string, string]) => (
          <div key={label} className="flex flex-wrap justify-between gap-x-2 py-1.5 text-xs">
            <dt className="text-muted">{label}</dt><dd className="break-words text-ink-2">{detail}</dd>
          </div>
        ))}
      </dl>}
      {!!checkedAt && <p className="mt-2 text-xs text-muted">Received {new Date(checkedAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</p>}
    </section>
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
        <ol className="relative space-y-3.5 before:absolute before:bottom-2 before:left-[4.5px] before:top-2 before:w-px before:bg-[#f5a524]/30">
          {items.slice(0, 6).map(a => {
            const title = VERB[a.type] ?? a.type.replace(/[._]/g, ' ').replace(/^./, (x: string) => x.toUpperCase())
            const rest = a.summary.replace(/^[^:—]+[:—]\s*/, '')
            const href = hrefFor(a.entity_type, a.entity_id)
            const body = <><span className="font-semibold text-ink">{title}</span><span className="text-ink-2"> — {rest}</span></>
            return (
              <li key={a.id} className="relative flex items-baseline gap-4 pl-6 text-[13.5px]">
                <span className={cx('absolute left-0 top-[6px] size-2.5 rounded-full ring-4 ring-surface', a.level === 'error' ? 'bg-bad' : a.level === 'warn' ? 'bg-amber' : 'bg-[#f5b94f]')} />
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

function ActiveProjects({ projects, unavailable }: { projects?: any[]; unavailable: boolean }) {
  return (
    <div className="panel px-6 py-5">
      <div className="mb-4 flex items-center justify-between"><h2 className="flex items-center gap-2.5 text-[17px] font-semibold"><FolderKanban className="size-5 text-ink-2" strokeWidth={1.6} />Active Projects</h2>
        <Link to="/projects" className="inline-flex items-center gap-1 text-[13px] text-accent-ink hover:underline">All Projects <ArrowUpRight className="size-3.5" /></Link></div>
      {unavailable && <p className="mb-2 text-xs text-amber">{projects ? 'Last known projects' : 'Project feed unavailable'}</p>}
      {!projects ? (unavailable ? null : <Skeleton className="h-28" />) : !projects.length ? (
        <Link to="/projects?new=1" className="flex h-36 flex-col items-center justify-center gap-1 rounded-xl border border-dashed border-line-strong text-[13.5px] text-muted hover:text-ink"><Plus className="size-5 text-[#f5b94f]" />Create your first project</Link>
      ) : (
        <div className="grid gap-3">
          {projects.slice(0, 3).map((p, i) => {
            const I = PROJECT_ICONS[p.id % PROJECT_ICONS.length]
            return (
              <Link key={p.id} to={`/projects/${p.id}`}
                className={cx('group flex flex-col rounded-xl border p-4 transition-all hover:-translate-y-0.5',
                  i === 0 ? 'border-[#f5a524]/50 bg-gradient-to-b from-[#d97808]/20 to-[#d97808]/[0.04] shadow-[0_0_30px_-10px_rgba(245,165,36,0.48)]' : 'border-line bg-raised/60 hover:border-line-strong')}>
                <div className="flex items-start justify-between"><I className="size-7 text-[#f5cf83]" strokeWidth={1.5} /><span className="text-[14px] font-semibold tabular-nums">{p.stats.progress}%</span></div>
                <div className="mt-3 truncate text-[15.5px] font-semibold">{p.name}</div>
                <div className="mb-4 line-clamp-1 text-[12.5px] text-ink-2">{p.description || `${p.stats.open} open tasks`}</div>
                <div className="mt-auto h-1.5 overflow-hidden rounded-full bg-white/[0.07]"><div className="h-full rounded-full bg-gradient-to-r from-[#d97808] to-[#ffd477]" style={{ width: `${p.stats.progress}%` }} /></div>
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
