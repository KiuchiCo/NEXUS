import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, CheckSquare, ListTree, Pencil, Plus, Search, Sparkles, Trash2, X } from 'lucide-react'
import { ActionCentre } from '../components/Intel'
import { api } from '../lib/api'
import { date, datetime } from '../lib/format'
import { Badge, Button, Card, Confirm, MoreOptions, cx, Dialog, Drawer, EmptyState, ErrorState, Field, IconButton, Input, Loading, Meta, PageHeader,
  PriorityBadge, Progress, SectionTitle, Select, StatusBadge, Textarea, useToast } from '../components/ui'

const COLUMNS = [['proposed', 'Proposed'], ['backlog', 'Backlog'], ['todo', 'To do'], ['in_progress', 'In progress'], ['blocked', 'Blocked'], ['done', 'Completed']] as const
const EDIT_STATUSES = [['backlog', 'Backlog'], ['todo', 'To do'], ['in_progress', 'In progress'], ['blocked', 'Blocked'], ['cancelled', 'Cancelled']] as const
const PRIORITIES = ['low', 'medium', 'high', 'critical']

export default function Tasks() {
  const [params, setParams] = useSearchParams()
  const [editing, setEditing] = useState<any | null>(null)
  const [f, setF] = useState({ q: '', project_id: '', priority: '', sort: 'priority' })
  const [view, setView] = useState<'board' | 'list'>('board')
  const [group, setGroup] = useState<'status' | 'project' | 'agent'>('status')
  const agents = useQuery({ queryKey: ['agents'], queryFn: () => api.get('/agents') })
  useEffect(() => { if (params.get('new')) { setEditing({}); setParams({}, { replace: true }) } }, [params, setParams])
  const q = useQuery({ queryKey: ['tasks', f], queryFn: () => api.get('/tasks', { ...f, limit: 200 }) })
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const qc = useQueryClient()
  const toast = useToast()
  const move = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) => status === 'todo_approve' ? api.post(`/tasks/${id}/approve`) : api.patch(`/tasks/${id}`, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['tasks'] }), onError: (e: Error) => toast(e.message, 'error'),
  })
  const openId = params.get('open')
  const items = (q.data?.items ?? []).filter((t: any) => t.status !== 'rejected' && !t.parent_id)
  const all = (q.data?.items ?? []).filter((t: any) => t.status !== 'rejected')

  return (
    <>
      <PageHeader eyebrow="Execution" title="Tasks" description="Your work and your agents' work in one place. When an agent suggests a task, it appears in a Proposed column until you approve it."
        actions={<Button variant="primary" icon={<Plus className="size-4" />} onClick={() => setEditing({})}>New task</Button>} />
      <div className="mb-5"><ActionCentre title="Needs attention" limit={4} empty={false} exclude={['approval', 'memories:', 'system', 'decision']} /></div>
      <div className="mb-5 flex flex-wrap gap-2">
        <div className="relative min-w-60 flex-1"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <Input className="pl-9" placeholder="Filter tasks" value={f.q} onChange={e => setF({ ...f, q: e.target.value })} /></div>
        <Select className="w-48" value={f.project_id} onChange={e => setF({ ...f, project_id: e.target.value })} aria-label="Project"><option value="">All projects</option>{projects.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select>
        <Select className="w-36" value={f.priority} onChange={e => setF({ ...f, priority: e.target.value })} aria-label="Priority"><option value="">Any priority</option>{PRIORITIES.map(p => <option key={p}>{p}</option>)}</Select>
        <div className="flex rounded-lg border border-line bg-raised p-0.5 text-[12.5px]">{(['board', 'list'] as const).map(v => <button key={v} onClick={() => setView(v)} className={cx('rounded-md px-3 py-1.5 capitalize', view === v ? 'bg-accent-soft text-ink' : 'text-muted hover:text-ink')}>{v}</button>)}</div>
        {view === 'list' && <>
          <Select className="w-36" value={f.sort} onChange={e => setF({ ...f, sort: e.target.value })} aria-label="Sort">{[['priority', 'Priority'], ['due', 'Due date'], ['updated', 'Updated'], ['created', 'Created'], ['title', 'Title']].map(([v, l]) => <option key={v} value={v}>Sort: {l}</option>)}</Select>
          <Select className="w-40" value={group} onChange={e => setGroup(e.target.value as any)} aria-label="Group">{[['status', 'Status'], ['project', 'Project'], ['agent', 'Agent']].map(([v, l]) => <option key={v} value={v}>Group: {l}</option>)}</Select></>}
      </div>
      {q.isLoading ? <Loading /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !items.length && !f.q ? (
        <EmptyState icon={<CheckSquare className="size-7" />} title="No tasks yet" action={<Button variant="primary" onClick={() => setEditing({})}>Create a task</Button>}>Create tasks yourself, or let the Project Agent propose them.</EmptyState>
      ) : view === 'list' ? <TaskList items={all} group={group} projects={projects.data ?? []} agents={agents.data ?? []} open={id => setParams({ open: String(id) })} /> : (
        <div className="flex gap-3 overflow-x-auto pb-3">
          {/* Fixed-width lanes that scroll sideways; "Proposed" only appears when an agent proposed something. */}
          {COLUMNS.filter(([st]) => st !== 'proposed' || items.some((t: any) => t.status === 'proposed')).map(([status, label]) => {
            const col = items.filter((t: any) => t.status === status)
            return (
              <div key={status} className="w-64 shrink-0 rounded-xl border border-line bg-surface/60 p-2"
                onDragOver={e => e.preventDefault()}
                onDrop={e => { const id = +e.dataTransfer.getData('task'); const t = items.find((x: any) => x.id === id); if (t && status === 'done') setParams({ open: String(id) }); else if (t && t.status !== status && status !== 'proposed') move.mutate({ id, status: t.status === 'proposed' && status === 'todo' ? 'todo_approve' : status }) }}>
                <div className="flex items-center justify-between px-2 pb-2 pt-1 text-[12.5px] font-medium text-ink-2">{label}<span className="text-muted">{col.length}</span></div>
                <div className="space-y-2">
                  {col.map((t: any) => (
                    <div key={t.id} draggable={t.status !== 'proposed'} onDragStart={e => e.dataTransfer.setData('task', String(t.id))}
                      onClick={() => setParams({ open: String(t.id) })}
                      className={cx('cursor-pointer rounded-md border bg-surface p-3 shadow-[var(--shadow-card)] transition-colors hover:border-line-strong', t.status === 'proposed' ? 'border-accent/30' : 'border-line')}>
                      <div className="text-[13.5px] font-medium leading-snug">{t.title}</div>
                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        <PriorityBadge priority={t.priority} />
                        {t.status === 'done' && t.verified === false && <Badge tone="amber">verification needed</Badge>}
                        {t.due_date && <span className={cx('text-[11.5px]', new Date(t.due_date) < new Date() && t.status !== 'done' ? 'text-bad' : 'text-muted')}>{date(t.due_date)}</span>}
                        {t.created_by !== 'user' && <Badge tone="blue">{t.created_by.replace('agent:', '')}</Badge>}
                        {t.waiting_on?.length > 0 && <Badge tone="amber">waiting on {t.waiting_on.length}</Badge>}
                      </div>
                      {t.progress > 0 && t.status !== 'done' && <div className="mt-2"><Progress value={t.progress} /></div>}
                      {t.status === 'proposed' && (
                        <div className="mt-2.5 flex gap-1.5" onClick={e => e.stopPropagation()}>
                          <Button size="sm" variant="primary" icon={<Check className="size-3" />} onClick={() => move.mutate({ id: t.id, status: 'todo_approve' })}>Approve</Button>
                          <Button size="sm" variant="ghost" icon={<X className="size-3" />} onClick={() => api.post(`/tasks/${t.id}/reject`).then(() => qc.invalidateQueries({ queryKey: ['tasks'] }))}>Reject</Button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )
          })}
        </div>
      )}
      {openId && <TaskDrawer id={+openId} onClose={() => setParams({})} onEdit={t => setEditing(t)} />}
      {editing && <TaskEditor task={editing} onClose={() => setEditing(null)} />}
    </>
  )
}

export function TaskEditor({ task, onClose }: { task: any; onClose: () => void }) {
  const isNew = !task.id
  const [more, setMore] = useState(!isNew)
  const [f, setF] = useState<any>({ title: '', description: '', status: 'todo', priority: 'medium', project_id: '', assigned_agent_id: '', parent_id: '',
    depends_on: [], notes: '', progress: 0, ...task, due_date: task.due_date ? new Date(task.due_date).toLocaleDateString('en-CA') : '' })
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const agents = useQuery({ queryKey: ['agents'], queryFn: () => api.get('/agents') })
  const others = useQuery({ queryKey: ['tasks', 'all'], queryFn: () => api.get('/tasks', { limit: 200 }) })
  const qc = useQueryClient()
  const toast = useToast()
  const save = useMutation({
    mutationFn: () => {
      const body: any = { title: f.title, description: f.description, priority: f.priority, notes: f.notes, depends_on: f.depends_on, criteria: f.criteria ?? '',
        project_id: f.project_id ? +f.project_id : null, assigned_agent_id: f.assigned_agent_id ? +f.assigned_agent_id : null,
        parent_id: f.parent_id ? +f.parent_id : null, due_date: f.due_date ? new Date(`${f.due_date}T23:59:59`).toISOString() : null } // end of the picked local day
      if (!isNew) { body.status = f.status; body.progress = +f.progress } else body.status = f.status
      return isNew ? api.post('/tasks', body) : api.patch(`/tasks/${task.id}`, { ...body, expected_updated_at: task.updated_at })
    },
    onSuccess: () => { toast(isNew ? 'Task created' : 'Task updated'); qc.invalidateQueries({ queryKey: ['tasks'] }); qc.invalidateQueries({ queryKey: ['task'] }); qc.invalidateQueries({ queryKey: ['project'] }); onClose() },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value })
  const candidates = (others.data?.items ?? []).filter((t: any) => t.id !== task.id && t.status !== 'rejected')
  return (
    <Dialog open onClose={onClose} title={isNew ? 'New task' : 'Edit task'} wide
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.title.trim()} loading={save.isPending} onClick={() => save.mutate()}>{isNew ? 'Create task' : 'Save'}</Button></>}>
      <div className="grid gap-4 md:grid-cols-3">
        <Field label="Title" className="md:col-span-3"><Input autoFocus value={f.title} onChange={set('title')} /></Field>
        <Field label="Details (optional)" className="md:col-span-3"><Textarea rows={2} value={f.description} onChange={set('description')} /></Field>
        <Field label="Priority"><Select value={f.priority} onChange={set('priority')}>{PRIORITIES.map(p => <option key={p}>{p}</option>)}</Select></Field>
        <Field label="Due date"><Input type="date" value={f.due_date} onChange={set('due_date')} /></Field>
        <Field label="Project"><Select value={f.project_id ?? ''} onChange={set('project_id')}><option value="">No project</option>{projects.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
        <MoreOptions open={more} onToggle={() => setMore(m => !m)} what="status, agent, dependencies, completion criteria, notes" className="md:col-span-3" />
        {more && <>
        <Field label="Status"><Select value={f.status} onChange={set('status')}>{f.status === 'done' && <option value="done">Completed (verified)</option>}{EDIT_STATUSES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select></Field>
        <Field label="Assigned agent" hint="Optional. An agent can then work on it with “Run with agent”."><Select value={f.assigned_agent_id ?? ''} onChange={set('assigned_agent_id')}><option value="">Unassigned</option>{agents.data?.map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}</Select></Field>
        <Field label="Parent task"><Select value={f.parent_id ?? ''} onChange={set('parent_id')}><option value="">None (top level)</option>{candidates.map((t: any) => <option key={t.id} value={t.id}>{t.title}</option>)}</Select></Field>
        <Field label="Depends on" className="md:col-span-3" hint="Hold ⌘/Ctrl to select several.">
          <select multiple value={f.depends_on.map(String)} onChange={e => setF({ ...f, depends_on: Array.from(e.target.selectedOptions).map(o => +o.value) })}
            className="h-24 w-full rounded-md border border-line bg-surface px-2 py-1 text-[13px]">{candidates.map((t: any) => <option key={t.id} value={t.id}>{t.title}</option>)}</select>
        </Field>
        <Field label="Done when" className="md:col-span-3" hint="Completion criteria. Agents report against them; you check them before marking the task done."><Textarea rows={2} value={f.criteria ?? ''} onChange={set('criteria')} /></Field>
        {!isNew && <Field label={`Progress · ${f.progress}%`} className="md:col-span-3"><input type="range" min={0} max={100} step={5} value={f.progress} onChange={set('progress')} className="w-full accent-[#8b5cf6]" /></Field>}
        <Field label="Notes" className="md:col-span-3"><Textarea rows={3} value={f.notes} onChange={set('notes')} /></Field>
        </>}
      </div>
    </Dialog>
  )
}

function TaskDrawer({ id, onClose, onEdit }: { id: number; onClose: () => void; onEdit: (t: any) => void }) {
  const q = useQuery({ queryKey: ['task', id], queryFn: () => api.get(`/tasks/${id}`) })
  const agents = useQuery({ queryKey: ['agents'], queryFn: () => api.get('/agents') })
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const qc = useQueryClient()
  const toast = useToast()
  const [confirm, setConfirm] = useState(false)
  const [verifyOpen, setVerifyOpen] = useState(false)
  const [verifyEvidence, setVerifyEvidence] = useState('')
  const [verifyRunId, setVerifyRunId] = useState('')
  const del = useMutation({ mutationFn: () => api.del(`/tasks/${id}`), onSuccess: () => { toast('Task deleted'); qc.invalidateQueries({ queryKey: ['tasks'] }); onClose() } })
  const status = useMutation({ mutationFn: (s: string) => api.patch(`/tasks/${id}`, { status: s }), onSuccess: () => { qc.invalidateQueries({ queryKey: ['tasks'] }); qc.invalidateQueries({ queryKey: ['task', id] }) }, onError: (e: Error) => toast(e.message, 'error') })
  const [runAgent, setRunAgent] = useState('')
  const refresh = () => { qc.invalidateQueries({ queryKey: ['tasks'] }); qc.invalidateQueries({ queryKey: ['task', id] }) }
  const execute = useMutation({
    mutationFn: () => api.post(`/tasks/${id}/run`, { agent_id: runAgent ? +runAgent : undefined }),
    onSuccess: () => { toast('Agent started. Its result will appear here for you to review'); refresh() }, onError: (e: Error) => toast(e.message, 'error'),
  })
  const breakdown = useMutation({
    mutationFn: () => api.post(`/tasks/${id}/breakdown`),
    onSuccess: (r: any[]) => { toast(`${r.length} subtasks suggested. Approve the ones you want`); refresh() }, onError: (e: Error) => toast(e.message, 'error'),
  })
  const decide = useMutation({ mutationFn: ({ sid, ok }: { sid: number; ok: boolean }) => api.post(`/tasks/${sid}/${ok ? 'approve' : 'reject'}`), onSuccess: refresh })
  const t = q.data
  const latestCompletedRunId = t?.runs?.find((run: any) => run.status === 'completed')?.id
  useEffect(() => { setVerifyRunId(latestCompletedRunId ? String(latestCompletedRunId) : '') }, [latestCompletedRunId])
  const verify = useMutation({
    mutationFn: (outcome: 'passed' | 'failed') => api.post(`/tasks/${id}/verify`, {
      outcome, evidence: verifyEvidence, run_id: verifyRunId ? +verifyRunId : null,
    }),
    onSuccess: (result: any) => { toast(result.outcome === 'passed' ? 'Task completed with verification evidence' : 'Failed verification recorded'); setVerifyOpen(false); setVerifyEvidence(''); refresh() },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <Drawer open onClose={onClose} title={t?.title ?? 'Task'} actions={t && <>
      <IconButton label="Edit" onClick={() => onEdit(t)}><Pencil className="size-4" /></IconButton>
      <IconButton label="Delete" onClick={() => setConfirm(true)}><Trash2 className="size-4" /></IconButton></>}>
      {q.isLoading ? <Loading /> : q.isError ? <ErrorState error={q.error} /> : (
        <div className="space-y-6">
          <div className="flex flex-wrap gap-2">
            {EDIT_STATUSES.map(([v, l]) => (
              <button key={v} onClick={() => status.mutate(v)} disabled={t.status === 'proposed'}
                className={cx('rounded-md border px-2.5 py-1 text-[12.5px]', t.status === v ? 'border-accent bg-accent-soft text-accent-ink' : 'border-line text-ink-2 hover:bg-sunken', t.status === 'proposed' && 'opacity-40')}>{l}</button>
            ))}
            {t.status === 'done' ? <Button size="sm" variant="ghost" onClick={() => status.mutate('in_progress')}>Reopen</Button>
              : !['proposed', 'cancelled', 'rejected'].includes(t.status) && <Button size="sm" variant="primary" icon={<Check className="size-3.5" />} onClick={() => setVerifyOpen(v => !v)}>Complete with evidence</Button>}
          </div>
          {t.description && <p className="whitespace-pre-wrap text-[14px] text-ink-2">{t.description}</p>}
          <Meta items={[['Status', <StatusBadge status={t.status} />], ['Priority', <PriorityBadge priority={t.priority} />], ['Due', date(t.due_date)],
            ['Project', t.project_id ? <Link className="text-accent hover:underline" to={`/projects/${t.project_id}`}>{projects.data?.find((p: any) => p.id === t.project_id)?.name ?? `#${t.project_id}`}</Link> : '—'],
            ['Agent', agents.data?.find((a: any) => a.id === t.assigned_agent_id)?.name ?? '—'], ['Progress', `${t.progress}%`],
            ['Created by', t.created_by], ['Completed', t.completed_at ? datetime(t.completed_at) : '—']]} />
          {t.status === 'done' && !t.verifications?.some((v: any) => v.outcome === 'passed' && v.criteria_snapshot === t.criteria) &&
            <Card><p className="text-[13px] text-amber">This task's historical status is done, but no passing verification is recorded for its current criteria. Reopen it to review and record evidence.</p></Card>}
          {t.criteria && <section><SectionTitle>Done when</SectionTitle><p className="whitespace-pre-wrap text-[13.5px] text-ink-2">{t.criteria}</p></section>}
          {verifyOpen && <Card>
            <SectionTitle>Verify task completion</SectionTitle>
            <p className="mb-3 text-[12.5px] text-muted">Review the result against the task criteria. The agent's response alone is not verification. Record evidence for either outcome.</p>
            <div className="space-y-3">
              {t.runs.some((run: any) => run.status === 'completed') && <Field label="Agent result to review"><Select value={verifyRunId} onChange={e => setVerifyRunId(e.target.value)}><option value="">Manual or external evidence</option>{t.runs.filter((run: any) => run.status === 'completed').map((run: any) => <option key={run.id} value={run.id}>Run #{run.id} · {agents.data?.find((a: any) => a.id === run.agent_id)?.name}</option>)}</Select></Field>}
              <Field label="Verification evidence" hint="Describe the check performed and what confirmed or failed the acceptance criteria."><Textarea rows={4} value={verifyEvidence} onChange={e => setVerifyEvidence(e.target.value)} /></Field>
              <div className="flex flex-wrap gap-2"><Button size="sm" variant="ghost" disabled={verifyEvidence.trim().length < 12} loading={verify.isPending} onClick={() => verify.mutate('failed')}>Record failed check</Button>
                <Button size="sm" variant="primary" disabled={verifyEvidence.trim().length < 12} loading={verify.isPending} onClick={() => verify.mutate('passed')}>Verify and complete</Button></div>
            </div>
          </Card>}
          {t.verifications?.length > 0 && <section><SectionTitle>Verification history</SectionTitle><ul className="space-y-2">{t.verifications.map((v: any) => <li key={v.id} className="rounded-md border border-line p-3 text-[12.5px]">
            <div className="mb-1 flex items-center gap-2"><Badge tone={v.outcome === 'passed' ? 'green' : 'amber'}>{v.outcome}</Badge><span className="text-muted">{datetime(v.created_at)}{v.verifier_user_id ? ` · user #${v.verifier_user_id}` : ''}{v.run_id ? ` · run #${v.run_id}` : ''}</span></div>
            <p className="whitespace-pre-wrap text-ink-2">{v.evidence}</p>
          </li>)}</ul></section>}
          {!['proposed', 'done', 'cancelled', 'rejected'].includes(t.status) && (
            <div className="flex flex-wrap items-center gap-2">
              <Select className="h-9 w-48 text-[13px]" aria-label="Agent to run this task" value={runAgent || t.assigned_agent_id || ''} onChange={e => setRunAgent(e.target.value)}>
                <option value="">Choose an agent…</option>{agents.data?.filter((a: any) => a.status === 'active').map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}
              </Select>
              <Button icon={<Sparkles className="size-4" />} disabled={!(runAgent || t.assigned_agent_id) || t.dependencies.some((d: any) => !['done', 'cancelled'].includes(d.status))}
                loading={execute.isPending} onClick={() => execute.mutate()}>Run with agent</Button>
              <Button variant="ghost" icon={<ListTree className="size-4" />} loading={breakdown.isPending} onClick={() => breakdown.mutate()}>Break down</Button>
            </div>)}
          {t.runs.length > 0 && <section><SectionTitle>Agent work</SectionTitle><ul className="space-y-2">{t.runs.map((r: any) => (
            <li key={r.id} className="rounded-md border border-line p-3 text-[13px]">
              <div className="mb-1 flex items-center gap-2"><StatusBadge status={r.status} /><span className="text-muted">{agents.data?.find((a: any) => a.id === r.agent_id)?.name} · {datetime(r.created_at)}</span>
                <Link to={`/agents/${r.agent_id}?run=${r.id}`} className="ml-auto text-[12px] text-accent-ink hover:underline">Open run</Link></div>
              {(r.output || r.error) && <p className={cx('line-clamp-4 whitespace-pre-wrap', r.error ? 'text-bad' : 'text-ink-2')}>{r.error || r.output}</p>}
              {r.status === 'completed' && t.status !== 'done' && <p className="mt-1.5 text-[12px] text-muted">Check the result against “Done when” before marking the task completed.</p>}
            </li>))}</ul></section>}
          {t.dependencies.length > 0 && <section><SectionTitle>Depends on</SectionTitle><ul className="space-y-1.5">{t.dependencies.map((d: any) => <li key={d.id} className="flex items-center gap-2 text-[13px]"><StatusBadge status={d.status} /><Link to={`/tasks?open=${d.id}`} className="hover:underline">{d.title}</Link></li>)}</ul></section>}
          {t.blocks.length > 0 && <section><SectionTitle>Blocks</SectionTitle><ul className="space-y-1.5">{t.blocks.map((d: any) => <li key={d.id} className="flex items-center gap-2 text-[13px]"><StatusBadge status={d.status} /><Link to={`/tasks?open=${d.id}`} className="hover:underline">{d.title}</Link></li>)}</ul></section>}
          {t.subtasks.length > 0 && <section><SectionTitle>Subtasks</SectionTitle><ul className="space-y-1.5">{t.subtasks.map((d: any) => (
            <li key={d.id} className="flex items-center gap-2 text-[13px]"><StatusBadge status={d.status} /><Link to={`/tasks?open=${d.id}`} className="min-w-0 flex-1 truncate hover:underline">{d.title}</Link>
              {d.status === 'proposed' && <><Button size="sm" variant="ghost" onClick={() => decide.mutate({ sid: d.id, ok: false })}>Reject</Button><Button size="sm" variant="primary" onClick={() => decide.mutate({ sid: d.id, ok: true })}>Approve</Button></>}
            </li>))}</ul></section>}
          {t.notes && <section><SectionTitle>Notes</SectionTitle><p className="whitespace-pre-wrap text-[13.5px] text-ink-2">{t.notes}</p></section>}
          <section><SectionTitle>History</SectionTitle>
            <ol className="space-y-2 border-l border-line pl-4 text-[12.5px]">{[...t.history].reverse().map((h: any, i: number) => (
              <li key={i}><span className="text-muted">{datetime(h.at)} · {h.by}</span><div className="text-ink-2">{h.event === 'due_notified' ? 'Due-date reminder sent' : h.event ?? Object.entries(h.changes ?? {}).map(([k, v]) => `${k} → ${v}`).join(', ')}</div></li>))}</ol>
          </section>
        </div>
      )}
      <Confirm open={confirm} onClose={() => setConfirm(false)} onConfirm={() => del.mutate()} loading={del.isPending} title="Delete task?">This permanently deletes the task and its subtasks.</Confirm>
    </Drawer>
  )
}


function TaskList({ items, group, projects, agents, open }: { items: any[]; group: 'status' | 'project' | 'agent'; projects: any[]; agents: any[]; open: (id: number) => void }) {
  const key = (t: any) => group === 'status' ? t.status : group === 'project' ? (projects.find(p => p.id === t.project_id)?.name ?? 'No project')
    : (agents.find(a => a.id === t.assigned_agent_id)?.name ?? 'Unassigned')
  const groups = new Map<string, any[]>()
  items.forEach(t => groups.set(key(t), [...(groups.get(key(t)) ?? []), t]))
  return (
    <div className="space-y-5">
      {[...groups.entries()].map(([g, ts]) => (
        <Card key={g} pad={false}>
          <div className="flex items-center justify-between border-b border-line px-5 py-2.5 text-[13px] font-semibold capitalize">{g.replace('_', ' ')}<span className="font-normal text-muted">{ts.length}</span></div>
          <table className="w-full text-[13px]"><tbody className="divide-y divide-line">
            {ts.map(t => (
              <tr key={t.id} onClick={() => open(t.id)} className="cursor-pointer hover:bg-sunken/50">
                <td className="max-w-0 px-5 py-2.5"><div className="truncate font-medium">{t.title}</div>{t.parent_id && <div className="text-[11.5px] text-muted">subtask of #{t.parent_id}</div>}</td>
                <td className="w-32 px-2"><StatusBadge status={t.status} /></td>
                <td className="w-24 px-2"><PriorityBadge priority={t.priority} /></td>
                <td className={cx('w-28 px-2 text-[12px]', t.due_date && new Date(t.due_date) < new Date() && !['done', 'cancelled'].includes(t.status) ? 'text-bad' : 'text-muted')}>{t.due_date ? date(t.due_date) : '—'}</td>
                <td className="hidden w-40 truncate px-2 text-[12px] text-muted md:table-cell">{projects.find(p => p.id === t.project_id)?.name ?? ''}</td>
                <td className="w-20 px-5 text-right text-[12px] text-muted">{t.progress}%</td>
              </tr>))}
          </tbody></table>
        </Card>
      ))}
    </div>
  )
}
