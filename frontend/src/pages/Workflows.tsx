import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Play, Plus, Sparkles, Trash2, Workflow as WorkflowIcon, X } from 'lucide-react'
import { api } from '../lib/api'
import { ago, datetime } from '../lib/format'
import { Badge, Button, Card, Confirm, Dialog, Drawer, EmptyState, ErrorState, Field, Input, Loading, PageHeader, SectionTitle, Select,
  StatusBadge, Textarea, Toggle, useToast } from '../components/ui'

const ACTION_FIELDS: Record<string, { key: string; label: string; area?: boolean }[]> = {
  create_task: [{ key: 'title', label: 'Title' }, { key: 'description', label: 'Description', area: true }, { key: 'priority', label: 'Priority (low/medium/high/urgent)' }],
  create_memory: [{ key: 'title', label: 'Title' }, { key: 'content', label: 'Content', area: true }, { key: 'type', label: 'Type' }],
  run_agent: [{ key: 'agent', label: 'Agent' }, { key: 'prompt', label: 'What should it do?', area: true }],
  notify: [{ key: 'title', label: 'Title' }, { key: 'body', label: 'Body', area: true }],
  run_tool: [{ key: 'tool', label: 'Tool name' }],
  sync_integration: [{ key: 'integration_id', label: 'Connection' }],
  update_project: [{ key: 'project_id', label: 'Project' }, { key: 'status', label: 'New status (optional)' }, { key: 'note', label: 'Add a note', area: true }],
  update_graphify: [],
}
// Plain-language names; raw event ids stay available under "Something else (advanced)".
const EVENTS: Record<string, string> = {
  'memory.created': 'Something is saved to memory', 'memory.proposed': 'An agent suggests a memory', 'task.created': 'A task is created',
  'task.updated': 'A task changes', 'decision.recorded': 'A decision is recorded', 'document.uploaded': 'A document is uploaded',
  'project.created': 'A project is created', 'agent.run_completed': 'An agent finishes a job', 'agent.run_failed': 'An agent fails',
  'integration.synced': 'A connection finishes syncing',
}
const ACTIONS: Record<string, string> = {
  create_task: 'Create a task', create_memory: 'Save a memory', run_agent: 'Ask an agent to do something', notify: 'Notify me',
  run_tool: 'Run a tool (advanced)', sync_integration: 'Sync a connection', update_project: 'Update a project', update_graphify: 'Refresh the codebase map (developer)',
}
const PICK: Record<string, string> = { agent: 'agents', project_id: 'projects', integration_id: 'integrations' }
const EVERY: Record<number, string> = { 60: 'Every hour', 1440: 'Every day', 10080: 'Every week' }
const describe = (t: any) => t?.type === 'schedule' ? (EVERY[t.every_minutes] ?? `Every ${t.every_minutes} minutes`)
  : t?.type === 'event' ? `When ${(EVENTS[t.event] ?? t.event).replace(/^./, (c: string) => c.toLowerCase())}` : 'When you press Run'

const TEMPLATES = [
  { name: 'Follow up on decisions', description: 'Creates a follow-up task whenever a decision is recorded.', trigger: { type: 'event', event: 'decision.recorded' }, conditions: [],
    actions: [{ type: 'create_task', params: { title: 'Follow up: {{summary}}', priority: 'medium' }, requires_approval: false }] },
  { name: 'Daily project brief', description: 'Every day the Project Agent summarises progress, risks and next steps.', trigger: { type: 'schedule', every_minutes: 1440 }, conditions: [],
    actions: [{ type: 'run_agent', params: { agent: 'project', prompt: 'Summarise progress, risks and next steps across all active projects.' }, requires_approval: false }] },
  { name: 'Tell me when an agent fails', description: 'Sends a notification whenever an agent job fails.', trigger: { type: 'event', event: 'agent.run_failed' }, conditions: [],
    actions: [{ type: 'notify', params: { title: 'An agent failed', body: '{{summary}}' }, requires_approval: false }] },
]

export default function Workflows() {
  const q = useQuery({ queryKey: ['workflows'], queryFn: () => api.get('/workflows') })
  const [editing, setEditing] = useState<any | null>(null)
  const [open, setOpen] = useState<number | null>(null)
  const [params, setParams] = useSearchParams()
  useEffect(() => { if (params.get('new')) { setEditing({}); setParams({}, { replace: true }) } }, [params, setParams])
  const qc = useQueryClient()
  const toast = useToast()
  const run = useMutation({ mutationFn: (id: number) => api.post(`/workflows/${id}/run`), onSuccess: r => { toast(`Run ${r.status.replace('_', ' ')}`); qc.invalidateQueries({ queryKey: ['workflows'] }) }, onError: (e: Error) => toast(e.message, 'error') })
  const toggle = useMutation({ mutationFn: (w: any) => api.put(`/workflows/${w.id}`, { ...w, enabled: !w.enabled }), onSuccess: () => qc.invalidateQueries({ queryKey: ['workflows'] }) })
  return (
    <>
      <PageHeader eyebrow="AI" title="Automations" description="Let NEXUS do routine work for you: when something happens (or on a schedule), it runs the steps you choose. Anything risky waits for your approval first."
        actions={<Button variant="primary" icon={<Plus className="size-4" />} onClick={() => setEditing({})}>New automation</Button>} />
      {q.isLoading ? <Loading /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data.length ? (
        <EmptyState icon={<WorkflowIcon className="size-7" />} title="No workflows yet" action={<Button variant="primary" onClick={() => setEditing({})}>Create a workflow</Button>}>
          For example: when a decision is recorded, create a follow-up task; or every morning, ask the Project Agent for a status brief.
        </EmptyState>
      ) : (
        <Card pad={false}><ul className="divide-y divide-line">
          {q.data.map((w: any) => (
            <li key={w.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
              <button className="min-w-0 flex-1 text-left" onClick={() => setOpen(w.id)}>
                <div className="font-medium hover:text-accent">{w.name}</div>
                <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[12.5px] text-muted">
                  <Badge tone="blue">{describe(w.trigger)}</Badge>{w.conditions.length > 0 && <Badge>{w.conditions.length} condition{w.conditions.length > 1 && 's'}</Badge>}
                  <span>→ {w.actions.map((a: any) => (ACTIONS[a.type] ?? a.type).toLowerCase()).join(', then ')}</span></div>
              </button>
              <div className="text-right text-[12px] text-muted">{w.last_run ? <><StatusBadge status={w.last_run.status} /><div>{ago(w.last_run.started_at)}</div></> : 'Never run'}</div>
              <Toggle checked={w.enabled} onChange={() => toggle.mutate(w)} label="" />
              <Button size="sm" icon={<Play className="size-3.5" />} loading={run.isPending && run.variables === w.id} onClick={() => run.mutate(w.id)}>Run</Button>
              <Button size="sm" variant="ghost" onClick={() => setEditing(w)}>Edit</Button>
            </li>
          ))}
        </ul></Card>
      )}
      {editing && <WorkflowEditor wf={editing} onClose={() => setEditing(null)} />}
      {open && <RunsDrawer id={open} onClose={() => setOpen(null)} />}
    </>
  )
}

function WorkflowEditor({ wf, onClose }: { wf: any; onClose: () => void }) {
  const isNew = !wf.id
  const meta = useQuery({ queryKey: ['workflows', 'meta'], queryFn: () => api.get('/workflows/meta') })
  const [f, setF] = useState<any>({ name: '', description: '', enabled: true, trigger: { type: 'manual' }, conditions: [], actions: [{ type: 'notify', params: {}, requires_approval: false }], ...wf })
  const [confirm, setConfirm] = useState(false)
  const [ask, setAsk] = useState('')
  const [problems, setProblems] = useState<string[]>([])
  const draft = useMutation({ mutationFn: () => api.post('/workflows/draft', { request: ask }),
    onSuccess: d => { const { problems: p, model: _m, ...wf } = d; setProblems(p); setF({ ...f, ...wf }) }, onError: (e: Error) => setProblems([e.message]) })
  // Pick real things by name instead of typing ids.
  const pick: Record<string, any> = { agents: useQuery({ queryKey: ['agents'], queryFn: () => api.get('/agents') }),
    projects: useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') }), integrations: useQuery({ queryKey: ['integrations'], queryFn: () => api.get('/integrations') }) }
  const qc = useQueryClient()
  const toast = useToast()
  const save = useMutation({
    mutationFn: () => {
      const body = { name: f.name, description: f.description, enabled: f.enabled, trigger: f.trigger, conditions: f.conditions, actions: f.actions }
      return isNew ? api.post('/workflows', body) : api.put(`/workflows/${wf.id}`, body)
    },
    onSuccess: () => { toast('Automation saved'); qc.invalidateQueries({ queryKey: ['workflows'] }); onClose() }, onError: (e: Error) => toast(e.message, 'error'),
  })
  const del = useMutation({ mutationFn: () => api.del(`/workflows/${wf.id}`), onSuccess: () => { toast('Automation deleted'); qc.invalidateQueries({ queryKey: ['workflows'] }); onClose() } })
  const setAction = (i: number, patch: any) => setF({ ...f, actions: f.actions.map((a: any, j: number) => j === i ? { ...a, ...patch } : a) })
  const setCond = (i: number, patch: any) => setF({ ...f, conditions: f.conditions.map((c: any, j: number) => j === i ? { ...c, ...patch } : c) })
  return (
    <Dialog open onClose={onClose} title={isNew ? 'New automation' : 'Edit automation'} wide
      footer={<>{!isNew && <Button variant="danger" className="mr-auto" icon={<Trash2 className="size-3.5" />} onClick={() => setConfirm(true)}>Delete</Button>}
        <Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.name.trim() || !f.actions.length} loading={save.isPending} onClick={() => save.mutate()}>Save automation</Button></>}>
      <div className="space-y-6">
        {isNew && !f.name && <section>
          <div className="mb-2 text-[13px] font-medium">Describe it in your own words</div>
          <div className="flex gap-2"><Input value={ask} onChange={e => setAsk(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && ask.trim().length > 4) draft.mutate() }}
            placeholder="e.g. Every Monday morning, ask the Project Agent for a status brief and notify me" aria-label="Describe the automation" />
            <Button loading={draft.isPending} disabled={ask.trim().length < 5} icon={<Sparkles className="size-3.5" />} onClick={() => draft.mutate()}>Draft</Button></div>
          <div className="mt-1 text-[12px] text-muted">NEXUS drafts the trigger, conditions and steps. You review them here; it is saved switched off.</div>
        </section>}
        {problems.length > 0 && <div className="rounded-md border border-amber/35 bg-amber-soft px-3 py-2 text-[12.5px]">{problems.map((p, i) => <div key={i}>{p}</div>)}</div>}
        {isNew && !f.name && <section>
          <div className="mb-2 text-[13px] font-medium">Or start from a template</div>
          <div className="grid gap-2 md:grid-cols-3">{TEMPLATES.map(t => (
            <button key={t.name} type="button" onClick={() => setF({ ...f, ...structuredClone(t) })} className="rounded-lg border border-line bg-raised/60 p-3 text-left hover:border-[#a78bfa]/50">
              <div className="text-[13.5px] font-medium">{t.name}</div><div className="mt-0.5 text-[12px] text-muted">{t.description}</div></button>))}</div>
          <div className="mt-3 text-[12px] text-muted">…or build one from scratch below.</div>
        </section>}
        <div className="grid gap-4 md:grid-cols-2">
          <Field label="Name"><Input autoFocus value={f.name} onChange={e => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="Description"><Input value={f.description} onChange={e => setF({ ...f, description: e.target.value })} /></Field>
        </div>
        <p className="rounded-lg bg-accent-soft px-3 py-2 text-[13px]"><span className="text-muted">This automation runs </span>{describe(f.trigger).replace(/^./, (c: string) => c.toLowerCase())}<span className="text-muted"> and will </span>{f.actions.map((a: any) => (ACTIONS[a.type] ?? a.type).toLowerCase()).join(', then ') || 'do nothing yet'}.</p>
        <section><SectionTitle>1 · When should it run?</SectionTitle>
          <div className="grid gap-4 md:grid-cols-2">
            <Field label="Runs"><Select value={f.trigger.type} onChange={e => setF({ ...f, trigger: e.target.value === 'schedule' ? { type: 'schedule', every_minutes: 1440 } : e.target.value === 'event' ? { type: 'event', event: 'task.created' } : { type: 'manual' } })}>
              <option value="event">When something happens</option><option value="schedule">On a schedule</option><option value="manual">Only when I press Run</option></Select></Field>
            {f.trigger.type === 'schedule' && <Field label="How often"><Select value={EVERY[f.trigger.every_minutes] ? f.trigger.every_minutes : 'custom'} onChange={e => e.target.value !== 'custom' && setF({ ...f, trigger: { ...f.trigger, every_minutes: +e.target.value } })}>
              {Object.entries(EVERY).map(([m, l]) => <option key={m} value={m}>{l}</option>)}<option value="custom">Custom (minutes)</option></Select>
              {!EVERY[f.trigger.every_minutes] && <Input className="mt-2" type="number" min={1} aria-label="Minutes between runs" value={f.trigger.every_minutes ?? 60} onChange={e => setF({ ...f, trigger: { ...f.trigger, every_minutes: +e.target.value } })} />}</Field>}
            {f.trigger.type === 'event' && <Field label="When" hint={EVENTS[f.trigger.event] ? undefined : 'Advanced: an event id such as task.updated, or task.* for every task event.'}>
              <Select value={EVENTS[f.trigger.event] ? f.trigger.event : 'custom'} onChange={e => setF({ ...f, trigger: { ...f.trigger, event: e.target.value === 'custom' ? '' : e.target.value } })}>
                {Object.entries(EVENTS).map(([k, l]) => <option key={k} value={k}>{l}</option>)}<option value="custom">Something else (advanced)…</option></Select>
              {!EVENTS[f.trigger.event] && <Input className="mt-2" list="wf-events" aria-label="Event id" value={f.trigger.event ?? ''} onChange={e => setF({ ...f, trigger: { ...f.trigger, event: e.target.value } })} />}
              <datalist id="wf-events">{meta.data?.events.map((ev: string) => <option key={ev} value={ev} />)}</datalist></Field>}
          </div>
        </section>
        <section><SectionTitle action={<Button size="sm" onClick={() => setF({ ...f, conditions: [...f.conditions, { field: 'summary', op: 'contains', value: '' }] })}>Add a filter</Button>}>Only if… (optional)</SectionTitle>
          {!f.conditions.length && <p className="text-[12.5px] text-muted">Runs every time. Add a filter to narrow it down, e.g. “summary contains vendor”. A task's new status shows in its summary, e.g. “→ blocked”.</p>}
          {f.conditions.map((c: any, i: number) => (
            <div key={i} className="mb-2 flex gap-2"><Select className="w-40" aria-label="Field" value={meta.data?.fields.includes(c.field) || String(c.field).startsWith('data.') ? c.field : ''} onChange={e => setCond(i, { field: e.target.value })}>
                <option value="" disabled>field…</option>{meta.data?.fields.map((x: string) => <option key={x} value={x}>{x.replace('_', ' ')}</option>)}</Select>
              <Select className="w-36" value={c.op} onChange={e => setCond(i, { op: e.target.value })}>{meta.data?.ops.map((o: string) => <option key={o}>{o}</option>)}</Select>
              <Input value={c.value} onChange={e => setCond(i, { value: e.target.value })} placeholder="value" disabled={c.op === 'exists'} />
              <Button variant="ghost" aria-label="Remove condition" onClick={() => setF({ ...f, conditions: f.conditions.filter((_: any, j: number) => j !== i) })}><X className="size-4" /></Button></div>
          ))}
        </section>
        <section><SectionTitle action={<Button size="sm" onClick={() => setF({ ...f, actions: [...f.actions, { type: 'notify', params: {}, requires_approval: false }] })}>Add a step</Button>}>2 · What should it do?</SectionTitle>
          <p className="-mt-1 mb-3 text-[12px] text-muted">Tip: write {'{{summary}}'} in a text box to insert what happened, e.g. the decision's title.</p>
          <div className="space-y-3">{f.actions.map((a: any, i: number) => (
            <div key={i} className="rounded-md border border-line p-3">
              <div className="mb-3 flex items-center gap-2"><span className="font-semibold text-accent-ink">{i + 1}.</span>
                <Select className="w-72" value={a.type} onChange={e => setAction(i, { type: e.target.value, params: {} })} aria-label={`Step ${i + 1}`}>{meta.data?.actions.map((t: string) => <option key={t} value={t}>{ACTIONS[t] ?? t}</option>)}</Select>
                <div className="ml-auto"><Toggle checked={a.requires_approval} onChange={v => setAction(i, { requires_approval: v })} label="Needs approval" /></div>
                <Button variant="ghost" aria-label="Remove action" onClick={() => setF({ ...f, actions: f.actions.filter((_: any, j: number) => j !== i) })}><X className="size-4" /></Button>
              </div>
              <div className="grid gap-3 md:grid-cols-2">{(ACTION_FIELDS[a.type] ?? []).map(fd => (
                <Field key={fd.key} label={fd.label} className={fd.area ? 'md:col-span-2' : ''}>
                  {fd.area ? <Textarea rows={2} value={a.params[fd.key] ?? ''} onChange={e => setAction(i, { params: { ...a.params, [fd.key]: e.target.value } })} />
                    : PICK[fd.key] ? <Select value={a.params[fd.key] ?? ''} onChange={e => setAction(i, { params: { ...a.params, [fd.key]: e.target.value } })}>
                        <option value="">Choose…</option>{(pick[PICK[fd.key]].data ?? []).map((o: any) => <option key={o.id} value={fd.key === 'agent' ? o.slug : o.id}>{o.name}</option>)}</Select>
                    : <Input value={a.params[fd.key] ?? ''} onChange={e => setAction(i, { params: { ...a.params, [fd.key]: e.target.value } })} />}</Field>))}
                {a.type === 'run_tool' && <Field label="Arguments (JSON)" className="md:col-span-2"><Textarea rows={2} defaultValue={JSON.stringify(a.params.args ?? {})} onBlur={e => { try { setAction(i, { params: { ...a.params, args: JSON.parse(e.target.value || '{}') } }) } catch { toast('Arguments must be valid JSON', 'error') } }} /></Field>}
              </div>
            </div>))}</div>
        </section>
      </div>
      <Confirm open={confirm} onClose={() => setConfirm(false)} onConfirm={() => del.mutate()} loading={del.isPending} title="Delete automation?">Its run history is deleted too.</Confirm>
    </Dialog>
  )
}

function RunsDrawer({ id, onClose }: { id: number; onClose: () => void }) {
  const q = useQuery({ queryKey: ['workflow', id], queryFn: () => api.get(`/workflows/${id}`) })
  return (
    <Drawer open onClose={onClose} title={q.data?.name ?? 'Workflow'}>
      {q.isLoading ? <Loading /> : q.isError ? <ErrorState error={q.error} /> : (
        <div className="space-y-4">
          <p className="text-[13.5px] text-ink-2">{q.data.description || describe(q.data.trigger)}</p>
          <SectionTitle>Run history</SectionTitle>
          {!q.data.runs.length && <p className="text-[13px] text-muted">No runs yet.</p>}
          {q.data.runs.map((r: any) => (
            <Card key={r.id} className="!p-4"><div className="mb-2 flex items-center gap-2"><StatusBadge status={r.status} /><span className="text-[12px] text-muted">#{r.id} · {datetime(r.started_at)}</span></div>
              {r.error && <div className="mb-2 text-[12.5px] text-bad">{r.error}</div>}
              <ol className="space-y-1 text-[12.5px]">{r.log.map((l: any, i: number) => <li key={i} className="text-ink-2">{l.approved_action !== undefined ? `✓ approved action ${l.approved_action + 1}` : `${l.type ?? 'run'} · ${l.status}${l.result ? ` — ${l.result}` : ''}${l.error ? ` — ${l.error}` : ''}${l.reason ? ` — ${l.reason}` : ''}`}</li>)}</ol>
            </Card>
          ))}
        </div>
      )}
    </Drawer>
  )
}
