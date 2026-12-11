import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FolderKanban, ListChecks, Network, Pencil, Plus, Sparkles, Trash2, X } from 'lucide-react'
import { ActionCentre, BriefingPanel, PlannerDialog } from '../components/Intel'
import { api } from '../lib/api'
import { ago, date, hrefFor } from '../lib/format'
import { Badge, Button, Card, Confirm, MoreOptions, Dialog, EmptyState, ErrorState, Field, Input, Loading, PageHeader, PriorityBadge, Progress,
  SectionTitle, Select, StatusBadge, Tabs, Textarea, useToast } from '../components/ui'
import { TaskEditor } from './Tasks'

const STATUSES = ['planning', 'active', 'paused', 'done', 'archived']

/** Mirrors the server's prefix rules (services/naming.validate_prefix) so the form can say what is wrong before saving. */
export function prefixError(prefix: string): string | null {
  const p = prefix.trim()
  if (!p) return null
  if (p.length > 60 || /[|\n\r\t]/.test(p)) return 'At most 60 characters, on one line, without the | separator.'
  if (/[:\]\[]$|^[[\-–—]/.test(p) || !/\w/.test(p)) return 'A plain name such as SYNTH: no brackets, trailing colon or leading dash.'
  return null
}

function NamingRepair({ pid, onClose }: { pid: number; onClose: () => void }) {
  const qc = useQueryClient()
  const toast = useToast()
  const q = useQuery({ queryKey: ['project-naming', pid], queryFn: () => api.get(`/projects/${pid}/naming`) })
  const stale: any[] = q.data?.stale ?? []
  const [on, setOn] = useState<Set<string>>(new Set())  // nothing is selected until the owner ticks it
  const key = (x: any) => `${x.type}:${x.id}`
  const chosen = stale.filter(x => on.has(key(x)))
  const run = useMutation({
    mutationFn: () => api.post(`/projects/${pid}/naming/repair`, { approve: true, records: chosen.map(x => [x.type, x.id]) }),
    onSuccess: (r: any) => { toast(r.all_verified ? `${r.repaired.length} title${r.repaired.length === 1 ? '' : 's'} rewritten and verified` : 'Some titles could not be verified', r.all_verified ? undefined : 'error'); qc.invalidateQueries({ queryKey: ['project'] }); qc.invalidateQueries({ queryKey: ['project-naming'] }); onClose() },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <Dialog open onClose={onClose} title="Titles that do not match the naming rule" wide
      footer={<><Button variant="ghost" onClick={onClose}>Close</Button><Button variant="primary" disabled={!chosen.length} loading={run.isPending} onClick={() => run.mutate()}>{chosen.length ? `Rewrite ${chosen.length} selected` : 'Select titles to rewrite'}</Button></>}>
      <p className="mb-3 text-[13px] text-muted">Nothing is changed until you confirm. Each rewrite keeps the previous title (version or history) and is logged in Activity.</p>
      {q.isLoading ? <Loading /> : !stale.length ? <p className="text-[13px] text-muted">Every title follows the rule.</p> : (<>
        <label className="mb-2 flex items-center gap-2 text-[12.5px] text-muted"><input type="checkbox" className="accent-[#8b5cf6]" checked={chosen.length === stale.length}
          onChange={e => setOn(e.target.checked ? new Set(stale.map(key)) : new Set())} />Select all {stale.length}</label>
        <ul className="divide-y divide-line">{stale.map(x => (
          <li key={key(x)} className="flex items-start gap-3 py-2 text-[13px]">
            <input type="checkbox" aria-label={`Rewrite ${x.old}`} className="mt-1 accent-[#8b5cf6]" checked={on.has(key(x))}
              onChange={() => setOn(o => { const n = new Set(o); n.has(key(x)) ? n.delete(key(x)) : n.add(key(x)); return n })} />
            <div className="min-w-0 flex-1"><div className="truncate text-muted line-through">{x.old}</div><div className="truncate">{x.new}</div></div>
            <Badge>{x.type}</Badge>
          </li>))}</ul></>)}
    </Dialog>
  )
}

function NamingCard({ pid }: { pid: number }) {
  const [open, setOpen] = useState(false)
  const q = useQuery({ queryKey: ['project-naming', pid], queryFn: () => api.get(`/projects/${pid}/naming`) })
  if (!q.data) return null
  const n = q.data.stale.length
  return (
    <Card><SectionTitle>Naming rule</SectionTitle>
      <p className="text-[13px]">{q.data.prefix ? <>Titles start with <code className="rounded bg-sunken px-1.5 py-0.5">{q.data.prefix} | </code></> : 'No prefix set: titles are saved as written.'}</p>
      {q.data.retired?.length > 0 && <p className="mt-1 text-[12px] text-muted">Earlier prefixes (still recognised): {q.data.retired.join(', ')}</p>}
      <p className="mt-2 text-[12px] text-muted">{n ? `${n} existing title${n === 1 ? '' : 's'} do not match.` : 'All existing titles match.'}</p>
      {n > 0 && <Button size="sm" className="mt-2" onClick={() => setOpen(true)}>Review titles</Button>}
      {open && <NamingRepair pid={pid} onClose={() => setOpen(false)} />}
    </Card>
  )
}

export default function Projects() {
  const [params, setParams] = useSearchParams()
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  const [editing, setEditing] = useState<any | null>(null)
  useEffect(() => { if (params.get('new')) { setEditing({}); setParams({}, { replace: true }) } }, [params, setParams])
  const q = useQuery({ queryKey: ['projects', status], queryFn: () => api.get('/projects', { status }) })

  const filtered = q.data?.filter((project: any) =>
    `${project.name} ${project.description ?? ''}`.toLowerCase().includes(search.trim().toLowerCase()))

  return (
    <div className="hud">
      <PageHeader title="Projects"  description="Each project carries its objectives, tasks, decisions, documents and memories, so any agent can pick up where the last one left off."
        actions={<>
          <Select className="w-36" value={status} onChange={e => setStatus(e.target.value)} aria-label="Status"><option value="">All statuses</option>{STATUSES.map(s => <option key={s}>{s}</option>)}</Select>
          <Button variant="primary" icon={<Plus className="size-4" />} onClick={() => setEditing({})}>New project</Button></>} />
      <Input className="mb-4 max-w-sm" value={search} onChange={e => setSearch(e.target.value)} aria-label="Search projects" placeholder="Search projects" />
      {q.isLoading ? <Loading /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data.length ? (
        <EmptyState icon={<FolderKanban className="size-7" />} title="No projects yet" action={<Button variant="primary" onClick={() => setEditing({})}>Create a project</Button>}>
          Projects give your agents durable context: what you are building, why, and what has been decided.
        </EmptyState>
      ) : !filtered?.length ? <p className="text-sm text-muted">No projects match this search.</p> : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((p: any) => (
            <Link key={p.id} to={`/projects/${p.id}`} className="group">
              <Card className="h-full transition-colors group-hover:border-line-strong">
                <div className="mb-2 flex flex-wrap items-start justify-between gap-3">
                  <h3 className="flex items-center gap-2 font-semibold text-[19px] leading-snug group-hover:text-accent"><span aria-hidden className="size-2.5 shrink-0 rounded-full" style={{ background: p.color ?? '#64748b', boxShadow: `0 0 8px ${p.color ?? 'transparent'}` }} />{p.name}</h3>
                  <div className="flex shrink-0 gap-1.5">{['at_risk', 'off_track'].includes(p.health) && <Badge tone={HEALTH[p.health][0]} dot>{HEALTH[p.health][1]}</Badge>}<StatusBadge status={p.status} /></div>
                </div>
                <p className="line-clamp-2 min-h-[2.6em] text-[13px] text-muted">{p.description || 'No description yet.'}</p>
                <div className="mt-4"><div className="mb-1.5 flex justify-between text-[12px] text-muted"><span>{p.stats.done} of {p.stats.total} tasks</span><span>{p.stats.progress}%</span></div><Progress value={p.stats.progress} /></div>
                <div className="mt-3 flex gap-3 text-[12px] text-muted"><span>{p.memories} memories</span><span>{p.objectives.length} objectives</span><span className="ml-auto">{ago(p.updated_at)}</span></div>
              </Card>
            </Link>
          ))}
        </div>
      )}
      {editing && <ProjectEditor project={editing} onClose={() => setEditing(null)} />}
    </div>
  )
}

function ProjectEditor({ project, onClose }: { project: any; onClose: () => void }) {
  const isNew = !project.id
  const [f, setF] = useState({ name: '', description: '', status: 'active', objectives: [] as string[], milestones: [] as any[], notes: '', naming_prefix: '', ...project, color: project.color ?? '' })
  const [ms, setMs] = useState({ title: '', due: '' })
  const [obj, setObj] = useState('')
  const [more, setMore] = useState(!isNew)
  const qc = useQueryClient()
  const nav = useNavigate()
  const toast = useToast()
  const save = useMutation({
    mutationFn: () => {
      const body = { name: f.name, description: f.description, status: f.status, objectives: f.objectives, milestones: f.milestones, notes: f.notes, naming_prefix: (f.naming_prefix ?? '').trim(), ...(f.color ? { color: f.color } : {}) }
      return isNew ? api.post('/projects', body) : api.patch(`/projects/${project.id}`, { ...body, expected_updated_at: project.updated_at })
    },
    onSuccess: p => { toast(isNew ? 'Project created' : 'Project updated'); qc.invalidateQueries({ queryKey: ['projects'] }); qc.invalidateQueries({ queryKey: ['project'] }); onClose(); if (isNew) nav(`/projects/${p.id}`) },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <Dialog open onClose={onClose} title={isNew ? 'New project' : 'Edit project'} wide
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.name.trim() || !!prefixError(f.naming_prefix ?? '')} loading={save.isPending} onClick={() => save.mutate()}>{isNew ? 'Create project' : 'Save'}</Button></>}>
      <div className="grid gap-4 md:grid-cols-[1fr_180px]">
        <Field label="Name" className="md:col-span-2"><Input autoFocus value={f.name} onChange={e => setF({ ...f, name: e.target.value })} placeholder="e.g. Website relaunch" /></Field>
        <Field label="What is it about?" hint="One or two sentences. NEXUS uses this as context whenever you ask about the project." className="md:col-span-2"><Textarea rows={3} value={f.description} onChange={e => setF({ ...f, description: e.target.value })} /></Field>
        <Field label="Title prefix" error={prefixError(f.naming_prefix ?? '') ?? undefined}
          hint={isNew ? 'Optional. Every record in this project is titled “prefix | name”. Leave empty for no prefix.' : 'Changing it never rewrites existing titles; review them afterwards on the project page.'}>
          <Input value={f.naming_prefix ?? ''} onChange={e => setF({ ...f, naming_prefix: e.target.value })} placeholder="e.g. SYNTH" maxLength={60} /></Field>
        <div className="self-end pb-2 text-[12.5px] text-muted">Example: <span className="text-ink">{(f.naming_prefix ?? '').trim() && !prefixError(f.naming_prefix ?? '') ? `${f.naming_prefix.trim()} | Architecture decisions` : 'Architecture decisions'}</span></div>
        <Field label="Colour" hint={isNew ? 'Its branches in the knowledge graph. Leave it and NEXUS picks one no other project uses.' : 'Its branches in the knowledge graph.'}>
          <div className="flex items-center gap-3"><input type="color" aria-label="Project colour" value={f.color || '#8b5cf6'} onChange={e => setF({ ...f, color: e.target.value })} className="h-9 w-14 cursor-pointer rounded border border-line bg-transparent p-0.5" />
            <span className="text-[12.5px] text-muted">{f.color ? f.color : 'Automatic'}</span>
            {f.color && isNew && <button type="button" className="text-[12px] text-accent-ink hover:underline" onClick={() => setF({ ...f, color: '' })}>Use automatic</button>}</div></Field>
        <MoreOptions open={more} onToggle={() => setMore(m => !m)} what="goals, milestones, status, notes" className="md:col-span-2" />
        {more && <>
        <Field label="Status"><Select value={f.status} onChange={e => setF({ ...f, status: e.target.value })}>{STATUSES.map(s => <option key={s}>{s}</option>)}</Select></Field>
        <Field label="Goals" className="md:col-span-2">
          <ul className="mb-2 space-y-1">{f.objectives.map((o: string, i: number) => (
            <li key={i} className="flex items-center gap-2 rounded bg-sunken px-2.5 py-1.5 text-[13px]"><span className="flex-1">{o}</span>
              <button type="button" aria-label="Remove objective" onClick={() => setF({ ...f, objectives: f.objectives.filter((_: string, j: number) => j !== i) })}><X className="size-3.5 text-muted" /></button></li>))}</ul>
          <div className="flex gap-2"><Input value={obj} onChange={e => setObj(e.target.value)} placeholder="Add an objective" onKeyDown={e => { if (e.key === 'Enter' && obj.trim()) { e.preventDefault(); setF({ ...f, objectives: [...f.objectives, obj.trim()] }); setObj('') } }} />
            <Button type="button" onClick={() => { if (obj.trim()) { setF({ ...f, objectives: [...f.objectives, obj.trim()] }); setObj('') } }}>Add</Button></div>
        </Field>
        <Field label="Milestones" className="md:col-span-2">
          <ul className="mb-2 space-y-1">{f.milestones.map((m: any, i: number) => (
            <li key={i} className="flex items-center gap-2 rounded bg-sunken px-2.5 py-1.5 text-[13px]">
              <input type="checkbox" className="accent-[#8b5cf6]" checked={!!m.done} onChange={() => setF({ ...f, milestones: f.milestones.map((x: any, j: number) => j === i ? { ...x, done: !x.done } : x) })} />
              <span className="flex-1">{m.title}</span><span className="text-muted">{m.due || ''}</span>
              <button type="button" aria-label="Remove milestone" onClick={() => setF({ ...f, milestones: f.milestones.filter((_: any, j: number) => j !== i) })}><X className="size-3.5 text-muted" /></button></li>))}</ul>
          <div className="flex gap-2"><Input value={ms.title} onChange={e => setMs({ ...ms, title: e.target.value })} placeholder="Milestone" /><Input type="date" className="w-44" value={ms.due} onChange={e => setMs({ ...ms, due: e.target.value })} />
            <Button type="button" onClick={() => { if (ms.title.trim()) { setF({ ...f, milestones: [...f.milestones, { title: ms.title.trim(), due: ms.due, done: false }] }); setMs({ title: '', due: '' }) } }}>Add</Button></div>
        </Field>
        <Field label="Notes" className="md:col-span-2"><Textarea rows={4} value={f.notes} onChange={e => setF({ ...f, notes: e.target.value })} /></Field>
        </>}
      </div>
    </Dialog>
  )
}

export function ProjectDetail() {
  const { id } = useParams()
  const pid = Number(id)
  const nav = useNavigate()
  const qc = useQueryClient()
  const toast = useToast()
  const [tab, setTab] = useState<'overview' | 'tasks' | 'knowledge' | 'timeline'>('overview')
  const [editing, setEditing] = useState(false)
  const [newTask, setNewTask] = useState(false)
  const [confirm, setConfirm] = useState(false)
  const [planning, setPlanning] = useState(false)
  const q = useQuery({ queryKey: ['project', pid], queryFn: () => api.get(`/projects/${pid}`) })
  const del = useMutation({ mutationFn: () => api.del(`/projects/${pid}`), onSuccess: () => { toast('Project deleted'); qc.invalidateQueries({ queryKey: ['projects'] }); nav('/projects') } })
  const run = useMutation({
    mutationFn: async () => {
      const agents = await api.get('/agents')
      const agent = agents.find((a: any) => a.slug === 'project')
      return api.post(`/agents/${agent.id}/run`, { input: 'Review this project: summarise progress against objectives, list risks and blocked work, and propose the next three tasks.', project_id: pid })
    },
    onSuccess: r => { toast('Project Agent is reviewing this project'); nav(`/agents/${r.agent_id}?run=${r.id}`) },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  if (q.isLoading) return <Loading />
  if (q.isError) return <ErrorState error={q.error} />
  const p = q.data
  const openTasks = p.tasks.filter((t: any) => !['done', 'rejected'].includes(t.status))

  return (
    <>
      <PageHeader eyebrow={<Link to="/projects" className="hover:underline">Projects</Link> as any} title={p.name} description={p.description}
        actions={<>
          <Button icon={<ListChecks className="size-4" />} onClick={() => setPlanning(true)}>Plan</Button>
          <Button icon={<Sparkles className="size-4" />} loading={run.isPending} onClick={() => run.mutate()}>Ask Project Agent</Button>
          <Button icon={<Pencil className="size-4" />} onClick={() => setEditing(true)}>Edit</Button>
          <Button variant="ghost" icon={<Trash2 className="size-4" />} onClick={() => setConfirm(true)}>Delete</Button></>} />
      <div className="mb-6 grid gap-6 md:grid-cols-[1fr_260px]">
        <div><div className="mb-1.5 flex justify-between text-[12.5px] text-muted"><span>{p.stats.done} of {p.stats.total} tasks complete</span><span>{p.stats.progress}%</span></div><Progress value={p.stats.progress} /></div>
        <div className="flex items-center justify-end gap-2"><StatusBadge status={p.status} /><span className="text-[12px] text-muted">updated {ago(p.updated_at)}</span></div>
      </div>
      {planning && <PlannerDialog projectId={pid} onClose={() => setPlanning(false)} />}
      <Tabs value={tab} onChange={setTab} tabs={[{ id: 'overview', label: 'Overview' }, { id: 'tasks', label: 'Tasks', count: p.tasks.length },
        { id: 'knowledge', label: 'Knowledge', count: p.memories.length + p.decisions.length + p.documents.length }, { id: 'timeline', label: 'Timeline' }]} />

      {tab === 'overview' && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="min-w-0 space-y-6 lg:col-span-2">
            <ActionCentre projectId={pid} title="Needs attention in this project" limit={5} empty={false} />
            <BriefingPanel projectId={pid} kinds={['project', 'resume']} />
            <Card><SectionTitle>Goals</SectionTitle>
              {!p.objectives.length ? <p className="text-[13px] text-muted">No goals yet. Add them with Edit.</p> :
                <ol className="space-y-2">{p.objectives.map((o: string, i: number) => <li key={i} className="flex gap-3 text-[14px]"><span className="font-semibold text-accent-ink">{i + 1}.</span>{o}</li>)}</ol>}
            </Card>
            <Card><SectionTitle action={<Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setNewTask(true)}>Task</Button>}>Open tasks</SectionTitle>
              {!openTasks.length ? <p className="text-[13px] text-muted">No open tasks. Add one with “+ Task”, or ask the Project Agent to suggest some.</p> : <TaskList tasks={openTasks} />}
            </Card>
            {p.milestones?.length > 0 && <Card><SectionTitle>Milestones</SectionTitle><ul className="space-y-2">{p.milestones.map((m: any, i: number) => (
              <li key={i} className="flex items-center gap-3 text-[13.5px]"><span className={m.done ? 'text-ok' : 'text-muted'}>{m.done ? '●' : '○'}</span><span className={m.done ? 'text-muted line-through' : ''}>{m.title}</span>{m.due && <span className="ml-auto text-[12px] text-muted">{date(m.due)}</span>}</li>))}</ul></Card>}
            <Card><SectionTitle>Agent activity</SectionTitle>
              {!p.runs?.length ? <p className="text-[13px] text-muted">No agent runs for this project yet.</p> : <ul className="divide-y divide-line">{p.runs.map((r: any) => (
                <li key={r.id}><Link to={`/agents/${r.agent_id}?run=${r.id}`} className="flex items-center gap-3 py-2 text-[13px] hover:text-accent-ink"><StatusBadge status={r.status} /><span className="flex-1 truncate">{r.input}</span><span className="text-[12px] text-muted">{r.agent_name} · {ago(r.created_at)}</span></Link></li>))}</ul>}
              {p.conversations?.length > 0 && <div className="mt-3 border-t border-line pt-3"><div className="mb-1 text-[12px] font-medium text-muted">Sessions</div>{p.conversations.map((c: any) => <Link key={c.id} to={`/intelligence/${c.id}`} className="block truncate text-[13px] hover:text-accent-ink">{c.title}</Link>)}</div>}
            </Card>
            {p.notes && <Card><SectionTitle>Notes</SectionTitle><p className="whitespace-pre-wrap text-[13.5px] text-ink-2">{p.notes}</p></Card>}
          </div>
          <div className="min-w-0 space-y-6">
            <HealthCard h={p.health} />
            <Card><SectionTitle>Recent decisions</SectionTitle>
              {!p.decisions.length ? <p className="text-[13px] text-muted">None yet.</p> : <ul className="space-y-2.5">{p.decisions.slice(0, 5).map((d: any) =>
                <li key={d.id}><Link to={`/decisions?open=${d.id}`} className="block text-[13px] font-medium hover:text-accent">{d.title}</Link><div className="text-[12px] text-muted">{date(d.decided_at)}</div></li>)}</ul>}
            </Card>
            <NamingCard pid={pid} />
            <Card><SectionTitle action={<Link to={`/graph?focus=${p.graph.nodes.find((n: any) => n.ref_type === 'project' && n.ref_id === pid)?.id ?? ''}`} className="text-[12.5px] text-accent-ink hover:underline"><Network className="inline size-3.5" /> See in graph</Link>}>Connected to this project</SectionTitle>
              <p className="text-[13px] text-muted">{p.graph.nodes.length > 1 ? `${p.graph.nodes.length - 1} linked items: tasks, notes, documents and decisions.` : 'Nothing linked yet. Tasks, memories, documents and decisions you add to this project appear here.'}</p>
              <p className="mt-2 text-[12px] text-muted">{p.all_agents ? 'All agents can use this project as context.' : `${p.agents.length} agents can use this project: ${p.agents.map((a: any) => a.name).join(', ')}.`}</p>
            </Card>
          </div>
        </div>
      )}
      {tab === 'tasks' && <Card><SectionTitle action={<Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setNewTask(true)}>Task</Button>}>All tasks</SectionTitle>{p.tasks.length ? <TaskList tasks={p.tasks} /> : <p className="text-[13px] text-muted">No tasks yet.</p>}</Card>}
      {tab === 'knowledge' && (
        <div className="grid gap-6 lg:grid-cols-3">
          {[['Memories', p.memories, 'memory'], ['Decisions', p.decisions, 'decision'], ['Documents', p.documents, 'document']].map(([label, items, type]: any) => (
            <Card key={label}><SectionTitle>{label}</SectionTitle>
              {!items.length ? <p className="text-[13px] text-muted">None linked.</p> : <ul className="space-y-2">{items.map((x: any) =>
                <li key={x.id}><Link to={hrefFor(type, x.id)!} className="block truncate text-[13px] hover:text-accent">{x.title}</Link></li>)}</ul>}
            </Card>
          ))}
        </div>
      )}
      {tab === 'timeline' && (
        <Card><ol className="relative space-y-4 border-l border-line pl-5">
          {p.timeline.map((e: any) => (
            <li key={`${e.kind}${e.id}`} className="relative"><span className="absolute -left-[25px] top-1.5 size-2 rounded-full bg-accent ring-4 ring-surface" />
              <div className="text-[12px] text-muted">{date(e.at)} · {e.kind}</div>
              <Link to={hrefFor(e.kind, e.id)!} className="text-[13.5px] hover:text-accent">{e.label}</Link></li>
          ))}
          {!p.timeline.length && <p className="text-[13px] text-muted">Nothing has happened yet.</p>}
        </ol></Card>
      )}
      {editing && <ProjectEditor project={p} onClose={() => setEditing(false)} />}
      {newTask && <TaskEditor task={{ project_id: pid }} onClose={() => { setNewTask(false); qc.invalidateQueries({ queryKey: ['project', pid] }) }} />}
      <Confirm open={confirm} onClose={() => setConfirm(false)} onConfirm={() => del.mutate()} loading={del.isPending} title="Delete project?">
        The project is removed permanently. Its tasks, memories, decisions and documents are kept but unlinked from it.
      </Confirm>
    </>
  )
}

function TaskList({ tasks }: { tasks: any[] }) {
  return (
    <ul className="divide-y divide-line">
      {tasks.map(t => (
        <li key={t.id}><Link to={`/tasks?open=${t.id}`} className="flex items-center gap-3 py-2.5 text-[13.5px] hover:text-accent">
          <StatusBadge status={t.status} /><span className="flex-1 truncate">{t.title}</span>
          {t.due_date && <span className="text-[12px] text-muted">{date(t.due_date)}</span>}<PriorityBadge priority={t.priority} />
          {t.created_by !== 'user' && <Badge tone="blue">{t.created_by}</Badge>}
        </Link></li>
      ))}
    </ul>
  )
}

const HEALTH: Record<string, ['green' | 'amber' | 'red' | 'neutral', string]> = { on_track: ['green', 'On track'], at_risk: ['amber', 'At risk'],
  off_track: ['red', 'Off track'], not_started: ['neutral', 'Not started'], done: ['neutral', 'Done'], archived: ['neutral', 'Archived'] }

/** Health is a status plus the signals that produced it, so the label is never a mystery number. */
function HealthCard({ h }: { h: any }) {
  const [tone, label] = HEALTH[h.status] ?? ['neutral', h.status]
  return (
    <Card><SectionTitle>Health</SectionTitle>
      <Badge tone={tone} dot>{label}</Badge>
      <ul className="mt-3 space-y-1.5">{h.signals.map((s: any) => (
        <li key={s.label} className="flex items-start gap-2 text-[13px]"><span className={s.ok ? 'text-ok' : 'text-amber'}>{s.ok ? '●' : '▲'}</span>
          <span className="w-20 shrink-0 text-muted">{s.label}</span><span className="text-ink-2">{s.detail}</span></li>))}</ul>
      <p className="mt-3 text-[11.5px] text-muted">Off track: 3+ overdue tasks or a missed milestone. At risk: anything overdue, blocked, or no change for 3 weeks.</p>
    </Card>
  )
}
