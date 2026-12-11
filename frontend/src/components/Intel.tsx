/* Intelligence building blocks shared by Home, Intelligence, Projects and Tasks:
   the Action Centre, briefings (incl. Resume work) and the planner. */
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlarmClock, Check, ChevronDown, CircleAlert, FileText, History, ListChecks, RefreshCw, Save, Shield, X } from 'lucide-react'
import { api } from '../lib/api'
import { ago, md } from '../lib/format'
import { Badge, Button, cx, Dialog, EmptyState, ErrorState, Field, Input, Loading, Select, Textarea, useToast } from './ui'

const KIND_TONE: Record<string, 'red' | 'amber' | 'violet' | 'blue' | 'neutral'> = {
  approval: 'violet', deadline: 'red', blocker: 'amber', failure: 'red', review: 'blue', decision: 'violet', system: 'amber',
}
const KIND_LABEL: Record<string, string> = {
  approval: 'Approval', deadline: 'Deadline', blocker: 'Blocked', failure: 'Failed', review: 'Review', decision: 'Decision', system: 'System',
}

export function useActionState() {
  const qc = useQueryClient()
  const toast = useToast()
  return useMutation({
    mutationFn: ({ key, state, hours }: { key: string; state: string; hours?: number; msg: string }) =>
      api.post(`/intelligence/actions/state?key=${encodeURIComponent(key)}`, { state, hours }),
    onSuccess: (_d, v) => { toast(v.msg); qc.invalidateQueries({ queryKey: ['actions'] }); qc.invalidateQueries({ queryKey: ['insights'] }) },
    onError: (e: Error) => toast(e.message, 'error'),
  })
}

/** Ranked list of what needs the owner, computed from records. `exclude` drops kinds shown elsewhere on the page. */
export function ActionCentre({ projectId, limit = 8, exclude = [], title = 'Action Centre', empty = true }:
  { projectId?: number; limit?: number; exclude?: string[]; title?: string; empty?: boolean }) {
  const qc = useQueryClient()
  const toast = useToast()
  const q = useQuery({ queryKey: ['actions', projectId ?? 'all'], queryFn: () => api.get('/intelligence/actions', projectId ? { project_id: projectId } : undefined) })
  const state = useActionState()
  const [all, setAll] = useState(false)
  const act = useMutation({
    mutationFn: ({ path, body, patch }: { path: string; body?: any; patch?: boolean; msg: string }) => patch ? api.patch(path, body) : api.post(path, body),
    onSuccess: (_d, v) => { toast(v.msg); qc.invalidateQueries() },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  const items = (q.data ?? []).filter((a: any) => !exclude.some(x => a.kind === x || a.key.startsWith(x)))
  if (q.isLoading) return <div className="panel p-5"><Loading label="Checking what needs you" /></div>
  if (q.isError) return <div className="panel p-5"><ErrorState error={q.error} retry={() => q.refetch()} /></div>
  if (!items.length && !empty) return null
  const shown = all ? items : items.slice(0, limit)
  return (
    <div className="panel px-5 py-4">
      <div className="mb-2 flex items-center gap-2">
        <CircleAlert className="size-4 text-accent-ink" /><h2 className="text-[15px] font-semibold">{title}</h2>
        {items.length > 0 && <Badge tone="violet">{items.length}</Badge>}
      </div>
      {!items.length ? <p className="py-3 text-[13px] text-muted">Nothing needs you right now. Deadlines, blockers, failures and approvals show up here.</p> : (
        <ul className="divide-y divide-line/70">
          {shown.map((a: any) => {
            const ref = a.ref ?? {}
            return (
              <li key={a.key} className="flex flex-wrap items-center gap-x-3 gap-y-1.5 py-2.5">
                <Badge tone={KIND_TONE[a.kind] ?? 'neutral'} className="w-[76px] justify-center">{KIND_LABEL[a.kind] ?? a.kind}</Badge>
                <div className="min-w-[11rem] flex-1">
                  <div className="line-clamp-2 text-[13.5px] leading-snug">{a.link && a.link !== '/' ? <Link to={a.link} className="hover:underline">{a.title}</Link> : a.title}</div>
                  <div className="line-clamp-2 text-[12px] text-muted">{a.reason}</div>
                </div>
                <div className="ml-auto flex items-center gap-1">
                  {a.verbs.includes('approve') && <>
                    <Button size="sm" variant="ghost" icon={<Shield className="size-3.5" />} onClick={() => act.mutate({ path: `/approvals/${ref.ref_id}/review`, msg: 'Security Agent is reviewing this action' })}>Security review</Button>
                    <Button size="sm" variant="ghost" onClick={() => act.mutate({ path: `/approvals/${ref.ref_id}/reject`, msg: 'Rejected' })}>Reject</Button>
                    <Button size="sm" variant="primary" onClick={() => act.mutate({ path: `/approvals/${ref.ref_id}/approve`, msg: 'Approved' })}>Approve</Button>
                  </>}
                  {a.verbs.includes('complete') && ref.ref_type === 'task' &&
                    <Link to={`/tasks?open=${ref.ref_id}`} className="inline-flex h-8 items-center gap-1.5 rounded-md px-2.5 text-[12.5px] text-ink-2 hover:bg-sunken hover:text-ink"><Check className="size-3.5" />Review and verify</Link>}
                  {a.verbs.includes('retry') &&
                    <Link to={a.link} className="inline-flex h-8 items-center gap-1.5 rounded-md px-2.5 text-[12.5px] text-ink-2 hover:bg-sunken hover:text-ink"><RefreshCw className="size-3.5" />Review and revise retry</Link>}
                  {!a.verbs.includes('approve') && <>
                    <button title="Snooze for a day" aria-label={`Snooze ${a.title} for a day`} onClick={() => state.mutate({ key: a.key, state: 'snoozed', hours: 24, msg: 'Snoozed until tomorrow' })}
                      className="flex size-8 items-center justify-center rounded-md text-muted hover:bg-sunken hover:text-ink"><AlarmClock className="size-3.5" /></button>
                    <button title="Dismiss" aria-label={`Dismiss ${a.title}`} onClick={() => state.mutate({ key: a.key, state: 'dismissed', msg: 'Dismissed' })}
                      className="flex size-8 items-center justify-center rounded-md text-muted hover:bg-sunken hover:text-ink"><X className="size-3.5" /></button>
                  </>}
                </div>
              </li>)
          })}
        </ul>)}
      {items.length > limit && <button onClick={() => setAll(x => !x)} className="mt-1 text-[12.5px] text-accent-ink hover:underline">{all ? 'Show fewer' : `Show all ${items.length}`}</button>}
    </div>
  )
}

/* ---------------- Briefings ---------------- */

const BRIEF_KINDS = [['daily', 'Daily'], ['weekly', 'Weekly'], ['project', 'Project'], ['resume', 'Resume work']] as const
type BriefKind = typeof BRIEF_KINDS[number][0]

export function BriefingView({ b, onRegenerate, regenerating, extra }: { b: any; onRegenerate?: () => void; regenerating?: boolean; extra?: React.ReactNode }) {
  const qc = useQueryClient()
  const toast = useToast()
  const [facts, setFacts] = useState(!b.text)
  const [savedId, setSavedId] = useState<number | null>(b.document_id ?? null)
  const save = useMutation({
    mutationFn: () => api.post('/intelligence/briefings/save', { kind: b.kind, title: b.title, text: b.text, facts: b.facts, project_id: b.project_id }),
    onSuccess: r => { setSavedId(r.document_id); toast(b.kind === 'resume' ? 'Saved as a continuation record: agents on this project will see it' : 'Briefing saved to Documents'); qc.invalidateQueries({ queryKey: ['briefings'] }) },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="min-w-0 flex-1 truncate text-[15px] font-semibold">{b.title}</h3>
        {b.model && <Badge>{b.model}</Badge>}
        {onRegenerate && <Button size="sm" variant="ghost" loading={regenerating} icon={<RefreshCw className="size-3.5" />} onClick={onRegenerate}>Regenerate</Button>}
        {savedId ? <Link to={`/documents?open=${savedId}`}><Badge tone="green">Saved</Badge></Link>
          : <Button size="sm" loading={save.isPending} icon={<Save className="size-3.5" />} onClick={() => save.mutate()}>{b.kind === 'resume' ? 'Save continuation' : 'Save'}</Button>}
        {extra}
      </div>
      {b.error && <p className="rounded-md border border-amber/35 bg-amber-soft px-3 py-2 text-[12.5px] text-ink-2">{b.error}</p>}
      {b.text && <div className="prose-nexus text-[13.5px]" dangerouslySetInnerHTML={{ __html: md(b.text) }} />}
      <button onClick={() => setFacts(f => !f)} className="flex items-center gap-1 text-[12.5px] text-muted hover:text-ink">
        <ChevronDown className={cx('size-3.5 transition', facts && 'rotate-180')} />{facts ? 'Hide' : 'Show'} the records this was built from
      </button>
      {facts && <div className="prose-nexus rounded-lg bg-sunken p-4 text-[12.5px]" dangerouslySetInnerHTML={{ __html: md(b.facts) }} />}
    </div>
  )
}

export function BriefingPanel({ projectId, kinds = ['daily', 'weekly', 'resume'] }: { projectId?: number; kinds?: BriefKind[] }) {
  const toast = useToast()
  const [kind, setKind] = useState<BriefKind | null>(null)
  const gen = useMutation({
    mutationFn: (k: BriefKind) => api.post('/intelligence/briefings', { kind: k, project_id: projectId }),
    onError: (e: Error) => toast(e.message, 'error'),
  })
  const run = (k: BriefKind) => { setKind(k); gen.mutate(k) }
  return (
    <div className="panel px-5 py-4">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <FileText className="size-4 text-accent-ink" /><h2 className="mr-auto text-[15px] font-semibold">Briefing</h2>
        {BRIEF_KINDS.filter(([k]) => kinds.includes(k)).map(([k, l]) =>
          <Button key={k} size="sm" variant={kind === k ? 'primary' : 'secondary'} loading={gen.isPending && kind === k} onClick={() => run(k)}>{l}</Button>)}
      </div>
      {gen.isPending ? <Loading label="Reading your records and writing the briefing" />
        : gen.data ? <BriefingView key={gen.data.title + gen.data.text.length} b={gen.data} onRegenerate={() => kind && run(kind)} regenerating={gen.isPending} />
          : <p className="text-[13px] text-muted">A briefing says what changed, what matters, what is blocked, which decisions remain and what to do next, written from your actual records{projectId ? ' for this project' : ''}. “Resume work” writes a continuation record so the next session starts where the last one stopped.</p>}
      <SavedBriefings projectId={projectId} />
    </div>
  )
}

function SavedBriefings({ projectId }: { projectId?: number }) {
  const q = useQuery({ queryKey: ['briefings', projectId ?? 'all'], queryFn: () => api.get('/intelligence/briefings', projectId ? { project_id: projectId } : undefined) })
  if (!q.data?.length) return null
  return (
    <details className="mt-4 border-t border-line pt-3">
      <summary className="flex cursor-pointer items-center gap-1.5 text-[12.5px] text-muted hover:text-ink"><History className="size-3.5" />Saved briefings ({q.data.length})</summary>
      <ul className="mt-2 space-y-1">
        {q.data.slice(0, 8).map((d: any) => (
          <li key={d.id} className="flex items-center gap-2 text-[12.5px]">
            <Badge tone={d.category === 'continuation' ? 'violet' : 'neutral'}>{d.category === 'continuation' ? 'resume' : 'brief'}</Badge>
            <Link to={`/documents?open=${d.id}`} className="min-w-0 flex-1 truncate hover:underline">{d.title}</Link>
            <span className="text-muted">{ago(d.created_at)}</span>
          </li>))}
      </ul>
    </details>
  )
}

/** Pick what to resume (a project or a session), then read and save its continuation record. */
export function ResumeDialog({ onClose }: { onClose: () => void }) {
  const nav = useNavigate()
  const toast = useToast()
  const cands = useQuery({ queryKey: ['resume-candidates'], queryFn: () => api.get('/intelligence/resume-candidates') })
  const [pick, setPick] = useState<{ project_id?: number; conversation_id?: number; label: string } | null>(null)
  const gen = useMutation({ mutationFn: (p: any) => api.post('/intelligence/briefings', { kind: 'resume', project_id: p.project_id, conversation_id: p.conversation_id }),
    onError: (e: Error) => toast(e.message, 'error') })
  const open = useMutation({
    mutationFn: async () => {
      if (pick?.conversation_id) return { id: pick.conversation_id }
      return api.post('/ai/conversations', { project_id: pick?.project_id, title: `Resume: ${pick?.label}` })
    },
    onSuccess: c => nav(`/intelligence/${c.id}`),
  })
  const choose = (p: any) => { setPick(p); gen.mutate(p) }
  return (
    <Dialog open onClose={onClose} title="Resume work" wide
      footer={pick && gen.data ? <><Button variant="ghost" onClick={() => { setPick(null); gen.reset() }}>Pick something else</Button>
        <Button variant="primary" loading={open.isPending} onClick={() => open.mutate()}>Continue in a session</Button></> : undefined}>
      {!pick ? (cands.isLoading ? <Loading /> : (
        <div className="space-y-4">
          <p className="text-[13px] text-muted">Choose what you were working on. NEXUS gathers the latest sessions, open tasks, decisions and the last continuation record for it. It never assumes a new session belongs to the previous one.</p>
          {[['Projects', cands.data?.projects ?? [], (x: any) => ({ project_id: x.id, label: x.name })],
            ['Sessions', cands.data?.conversations ?? [], (x: any) => ({ conversation_id: x.id, label: x.title })]].map(([label, list, mk]: any) => list.length > 0 && (
            <div key={label}>
              <div className="mb-1.5 text-[12px] font-medium text-muted">{label}</div>
              <div className="grid gap-2 sm:grid-cols-2">
                {list.map((x: any) => (
                  <button key={x.id} onClick={() => choose(mk(x))} className="rounded-lg border border-line bg-raised px-3 py-2.5 text-left hover:border-accent/40">
                    <div className="truncate text-[13.5px]">{x.name ?? x.title}</div>
                    <div className="text-[12px] text-muted">last work {ago(x.last_work)}</div>
                  </button>))}
              </div>
            </div>))}
          {!cands.data?.projects?.length && !cands.data?.conversations?.length && <EmptyState title="Nothing to resume yet">Start a project or an Ask J.A.R.V.I.S. session first.</EmptyState>}
        </div>))
        : gen.isPending ? <Loading label={`Gathering where “${pick.label}” stands`} />
          : gen.data ? <BriefingView b={gen.data} onRegenerate={() => gen.mutate(pick)} /> : null}
    </Dialog>
  )
}

/* ---------------- Planner ---------------- */

export function PlannerDialog({ projectId, onClose }: { projectId?: number; onClose: () => void }) {
  const qc = useQueryClient()
  const toast = useToast()
  const nav = useNavigate()
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const [objective, setObjective] = useState('')
  const [constraints, setConstraints] = useState('')
  const [target, setTarget] = useState<string>(projectId ? String(projectId) : 'new')
  const [newName, setNewName] = useState('')
  const [plan, setPlan] = useState<any>(null)
  const draft = useMutation({
    mutationFn: () => api.post('/intelligence/plan', { objective, constraints, project_id: target !== 'new' && target !== 'none' ? +target : undefined }),
    onSuccess: p => { setPlan(p); if (!newName) setNewName(p.objective.slice(0, 80)) },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  const apply = useMutation({
    mutationFn: () => api.post('/intelligence/plan/apply', { plan, project_id: target !== 'new' && target !== 'none' ? +target : undefined, new_project: target === 'new' ? newName : undefined }),
    onSuccess: r => { toast(`${r.task_ids.length} tasks created`); qc.invalidateQueries(); onClose(); nav(r.project_id ? `/projects/${r.project_id}` : '/tasks') },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  const edit = (pi: number, ti: number, patch: any) => setPlan((p: any) => ({ ...p, phases: p.phases.map((ph: any, i: number) => i !== pi ? ph
    : { ...ph, tasks: patch === null ? ph.tasks.filter((_: any, j: number) => j !== ti) : ph.tasks.map((t: any, j: number) => j === ti ? { ...t, ...patch } : t) }).filter((ph: any) => ph.tasks.length) }))
  const move = (pi: number, ti: number, d: number) => setPlan((p: any) => ({ ...p, phases: p.phases.map((ph: any, i: number) => {
    if (i !== pi || ti + d < 0 || ti + d >= ph.tasks.length) return ph
    const t = [...ph.tasks];[t[ti], t[ti + d]] = [t[ti + d], t[ti]]; return { ...ph, tasks: t }
  }) }))
  const count = plan?.phases.reduce((n: number, ph: any) => n + ph.tasks.length, 0) ?? 0
  return (
    <Dialog open onClose={onClose} title="Plan with J.A.R.V.I.S." wide
      footer={plan ? <><Button variant="ghost" onClick={() => setPlan(null)}>Change the objective</Button>
        <Button variant="primary" disabled={!count || (target === 'new' && !newName.trim())} loading={apply.isPending} onClick={() => apply.mutate()}>Create {count} task{count === 1 ? '' : 's'}</Button></>
        : <><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={objective.trim().length < 5} loading={draft.isPending} onClick={() => draft.mutate()}>Draft the plan</Button></>}>
      {!plan ? (
        <div className="space-y-4">
          <Field label="What do you want to achieve?"><Textarea rows={3} value={objective} onChange={e => setObjective(e.target.value)} placeholder="e.g. Launch the public beta of the importer by March" /></Field>
          <Field label="Constraints" hint="Optional: deadlines, budget, tools, things to avoid."><Textarea rows={2} value={constraints} onChange={e => setConstraints(e.target.value)} /></Field>
          <Field label="Put the tasks in"><Select value={target} onChange={e => setTarget(e.target.value)}>
            <option value="new">A new project</option><option value="none">No project</option>
            {projects.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </Select></Field>
          {draft.isPending && <Loading label="Checking existing work and drafting phases" />}
          <p className="text-[12.5px] text-muted">Nothing is created until you review the draft and press Create.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {plan.summary && <p className="text-[13.5px] text-ink-2">{plan.summary}</p>}
          {plan.skipped?.length > 0 && <p className="rounded-md border border-line bg-sunken px-3 py-2 text-[12.5px] text-muted">Left out because the project already has them: {plan.skipped.join('; ')}.</p>}
          {target === 'new' && <Field label="New project name"><Input value={newName} onChange={e => setNewName(e.target.value)} /></Field>}
          {plan.phases.map((ph: any, pi: number) => (
            <div key={pi} className="rounded-lg border border-line">
              <div className="border-b border-line px-3 py-2 text-[13px]"><span className="font-semibold">{ph.name}</span>{ph.milestone && <span className="text-muted"> · milestone: {ph.milestone}</span>}</div>
              <ul className="divide-y divide-line/70">
                {ph.tasks.map((t: any, ti: number) => (
                  <li key={ti} className="flex items-start gap-2 px-3 py-2">
                    <ListChecks className="mt-2 size-3.5 shrink-0 text-muted" />
                    <div className="min-w-0 flex-1 space-y-1">
                      <Input aria-label="Task title" value={t.title} onChange={e => edit(pi, ti, { title: e.target.value })} className="h-8 text-[13px]" />
                      <div className="flex flex-wrap gap-1.5 text-[11.5px]">
                        <Badge>{t.priority}</Badge>{t.agent && <Badge tone="violet">{t.agent} agent</Badge>}
                        {t.depends_on.length > 0 && <Badge tone="amber">after: {t.depends_on.join(', ')}</Badge>}
                        {t.criteria && <span className="text-muted">done when: {t.criteria}</span>}
                      </div>
                    </div>
                    <div className="flex flex-col">
                      <button aria-label="Move up" onClick={() => move(pi, ti, -1)} className="px-1 text-muted hover:text-ink">↑</button>
                      <button aria-label="Move down" onClick={() => move(pi, ti, 1)} className="px-1 text-muted hover:text-ink">↓</button>
                    </div>
                    <button aria-label={`Remove ${t.title}`} onClick={() => edit(pi, ti, null)} className="mt-1 rounded p-1 text-muted hover:bg-sunken hover:text-ink"><X className="size-3.5" /></button>
                  </li>))}
              </ul>
            </div>))}
          {plan.risks.length > 0 && <div><div className="mb-1 text-[12px] font-medium text-muted">Risks</div><ul className="list-disc pl-5 text-[13px] text-ink-2">{plan.risks.map((r: string, i: number) => <li key={i}>{r}</li>)}</ul></div>}
          {plan.context.length > 0 && <p className="text-[12px] text-muted">Considered: {plan.context.join(' · ')}</p>}
          <p className="text-[12px] text-muted">Drafted by {plan.model}. Edit titles, reorder or remove tasks before creating them.</p>
        </div>
      )}
    </Dialog>
  )
}
