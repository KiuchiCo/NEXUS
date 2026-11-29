import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Gavel, Link2, Pencil, Plus, Search, Sparkles, Trash2, X } from 'lucide-react'
import { api } from '../lib/api'
import { date, hrefFor, md } from '../lib/format'
import { Badge, Button, Card, Confirm, MoreOptions, Dialog, Drawer, EmptyState, ErrorState, Field, IconButton, Input, Loading, Meta, PageHeader,
  SectionTitle, Select, Textarea, useToast } from '../components/ui'

const DSTATUS = [['proposed', 'Proposed (still open)'], ['active', 'Active'], ['superseded', 'Superseded'], ['reversed', 'Reversed']] as const

export default function Decisions() {
  const [params, setParams] = useSearchParams()
  const [editing, setEditing] = useState<any | null>(null)
  const [f, setF] = useState({ q: '', project_id: '', status: '' })
  useEffect(() => { if (params.get('new')) { setEditing({}); setParams({}, { replace: true }) } }, [params, setParams])
  const q = useQuery({ queryKey: ['decisions', f], queryFn: () => api.get('/decisions', f) })
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const pname = (id: number) => projects.data?.find((p: any) => p.id === id)?.name
  const openId = params.get('open')

  // group by month for an editorial log layout
  const groups: [string, any[]][] = []
  for (const d of q.data?.items ?? []) {
    const k = new Date(d.decided_at).toLocaleDateString(undefined, { month: 'long', year: 'numeric' })
    const g = groups.find(x => x[0] === k)
    if (g) g[1].push(d); else groups.push([k, [d]])
  }
  return (
    <>
      <PageHeader eyebrow="Institutional memory" title="Decision log" description="What was decided, why, and what else was considered, searchable by meaning and linked into the knowledge graph."
        actions={<Button variant="primary" icon={<Plus className="size-4" />} onClick={() => setEditing({})}>Record decision</Button>} />
      <div className="mb-6 flex flex-wrap gap-2">
        <div className="relative min-w-60 flex-1"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <Input className="pl-9" placeholder="Filter decisions" value={f.q} onChange={e => setF({ ...f, q: e.target.value })} /></div>
        <Select className="w-48" value={f.project_id} onChange={e => setF({ ...f, project_id: e.target.value })} aria-label="Project"><option value="">All projects</option>{projects.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select>
        <Select className="w-40" value={f.status} onChange={e => setF({ ...f, status: e.target.value })} aria-label="Status"><option value="">Any status</option>{DSTATUS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>
      </div>
      {q.isLoading ? <Loading /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data.items.length ? (
        <EmptyState icon={<Gavel className="size-7" />} title="No decisions recorded" action={<Button variant="primary" onClick={() => setEditing({})}>Record a decision</Button>}>
          Capture decisions with their rationale so you, and your agents, never relitigate them blind.
        </EmptyState>
      ) : (
        <div className="space-y-8">
          {groups.map(([month, items]) => (
            <section key={month}>
              <h2 className="mb-3 font-semibold text-[15px] text-muted">{month}</h2>
              <Card pad={false}><ul className="divide-y divide-line">
                {items.map(d => (
                  <li key={d.id}><button onClick={() => setParams({ open: String(d.id) })} className="grid w-full grid-cols-[90px_1fr] gap-4 px-5 py-4 text-left hover:bg-sunken/40">
                    <span className="pt-0.5 text-[12px] text-muted">{date(d.decided_at)}</span>
                    <span className="min-w-0">
                      <span className="block font-medium text-ink">{d.title}</span>
                      <span className="mt-0.5 line-clamp-2 block text-[13px] text-ink-2">{d.decision}</span>
                      <span className="mt-1.5 flex flex-wrap gap-1.5">{d.project_id && <Badge tone="violet">{pname(d.project_id) ?? 'project'}</Badge>}
                        {d.status !== 'active' && <Badge tone={d.status === 'proposed' ? 'amber' : 'neutral'}>{d.status}</Badge>}
                        {d.review_at && new Date(d.review_at) <= new Date() && d.status === 'active' && <Badge tone="amber">review due</Badge>}
                        {d.alternatives.length > 0 && <Badge>{d.alternatives.length} alternatives</Badge>}{d.source !== 'user' && <Badge tone="blue">{d.source}</Badge>}</span>
                    </span>
                  </button></li>
                ))}
              </ul></Card>
            </section>
          ))}
        </div>
      )}
      {openId && <DecisionDrawer id={+openId} pname={pname} onClose={() => setParams({})} onEdit={d => setEditing(d)} />}
      {editing && <DecisionEditor decision={editing} onClose={() => setEditing(null)} />}
    </>
  )
}

function DecisionEditor({ decision, onClose }: { decision: any; onClose: () => void }) {
  const isNew = !decision.id
  const [f, setF] = useState<any>({ title: '', decision: '', context: '', rationale: '', alternatives: [], project_id: '', outcome: '', consequences: '', follow_up: '',
    risks: '', status: 'active', note: '', ...decision, decided_at: new Date(decision.decided_at ?? Date.now()).toLocaleDateString('en-CA'),
    review_at: decision.review_at ? new Date(decision.review_at).toLocaleDateString('en-CA') : '' })
  const [alt, setAlt] = useState('')
  const [more, setMore] = useState(!isNew)
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const qc = useQueryClient()
  const toast = useToast()
  const save = useMutation({
    mutationFn: () => {
      const body = { title: f.title, decision: f.decision, context: f.context, rationale: f.rationale, alternatives: f.alternatives, outcome: f.outcome, consequences: f.consequences,
        follow_up: f.follow_up, project_id: f.project_id ? +f.project_id : null, decided_at: new Date(`${f.decided_at}T12:00:00`).toISOString(),
        risks: f.risks, status: f.status, review_at: f.review_at ? new Date(`${f.review_at}T09:00:00`).toISOString() : null }
      return isNew ? api.post('/decisions', body) : api.patch(`/decisions/${decision.id}`, { ...body, note: f.note, expected_updated_at: decision.updated_at })
    },
    onSuccess: () => { toast(isNew ? 'Decision recorded' : 'Decision updated'); qc.invalidateQueries({ queryKey: ['decisions'] }); qc.invalidateQueries({ queryKey: ['decision'] }); onClose() },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value })
  const addAlt = () => { if (alt.trim()) { setF({ ...f, alternatives: [...f.alternatives, alt.trim()] }); setAlt('') } }
  return (
    <Dialog open onClose={onClose} title={isNew ? 'Record decision' : 'Edit decision'} wide
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.title.trim() || !f.decision.trim()} loading={save.isPending} onClick={() => save.mutate()}>Save</Button></>}>
      <div className="grid gap-4 md:grid-cols-[1fr_160px_200px]">
        <Field label="Title" className="md:col-span-2"><Input autoFocus value={f.title} onChange={set('title')} placeholder="e.g. Use Postgres for vectors" /></Field>
        <Field label="Project"><Select value={f.project_id ?? ''} onChange={set('project_id')}><option value="">No project</option>{projects.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
        <Field label="What did you decide?" className="md:col-span-3"><Textarea rows={2} value={f.decision} onChange={set('decision')} /></Field>
        <Field label="Why?" hint="The reason is what stops you, and your agents, from re-arguing this later." className="md:col-span-3"><Textarea rows={3} value={f.rationale} onChange={set('rationale')} /></Field>
        <MoreOptions open={more} onToggle={() => setMore(m => !m)} what="status, review date, context, alternatives, risks, outcome" className="md:col-span-3" />
        {more && <>
        <Field label="Status"><Select value={f.status} onChange={set('status')}>{DSTATUS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select></Field>
        <Field label="Date"><Input type="date" value={f.decided_at} onChange={set('decided_at')} /></Field>
        <Field label="Review on" hint="NEXUS reminds you to compare the outcome."><Input type="date" value={f.review_at} onChange={set('review_at')} /></Field>
        <Field label="Risks" className="md:col-span-3"><Textarea rows={2} value={f.risks} onChange={set('risks')} /></Field>
        <Field label="Context" className="md:col-span-3"><Textarea rows={2} value={f.context} onChange={set('context')} /></Field>
        <Field label="Alternatives considered" className="md:col-span-3">
          <div className="mb-2 flex flex-wrap gap-1.5">{f.alternatives.map((a: string, i: number) => <span key={i} className="inline-flex items-center gap-1 rounded bg-sunken px-2 py-1 text-[12.5px]">{a}<button type="button" aria-label="Remove" onClick={() => setF({ ...f, alternatives: f.alternatives.filter((_: string, j: number) => j !== i) })}><X className="size-3" /></button></span>)}</div>
          <div className="flex gap-2"><Input value={alt} onChange={e => setAlt(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); addAlt() } }} placeholder="Add an alternative" /><Button type="button" onClick={addAlt}>Add</Button></div>
        </Field>
        <Field label="Outcome" className="md:col-span-3"><Textarea rows={2} value={f.outcome} onChange={set('outcome')} placeholder="What happened as a result (fill in later)" /></Field>
        <Field label="Consequences" className="md:col-span-3"><Textarea rows={2} value={f.consequences} onChange={set('consequences')} placeholder="Trade-offs accepted, what this rules out" /></Field>
        <Field label="Follow-up" className="md:col-span-3"><Input value={f.follow_up} onChange={set('follow_up')} /></Field>
        </>}
        {!isNew && <Field label="Why is this changing?" hint="Optional. The previous version is kept in the history." className="md:col-span-3"><Input value={f.note} onChange={set('note')} /></Field>}
      </div>
    </Dialog>
  )
}

function DecisionDrawer({ id, pname, onClose, onEdit }: { id: number; pname: (id: number) => string | undefined; onClose: () => void; onEdit: (d: any) => void }) {
  const q = useQuery({ queryKey: ['decision', id], queryFn: () => api.get(`/decisions/${id}`) })
  const qc = useQueryClient()
  const toast = useToast()
  const [confirm, setConfirm] = useState(false)
  const [linking, setLinking] = useState(false)
  const del = useMutation({ mutationFn: () => api.del(`/decisions/${id}`), onSuccess: () => { toast('Decision deleted'); qc.invalidateQueries({ queryKey: ['decisions'] }); onClose() } })
  const analyse = useMutation({ mutationFn: () => api.post(`/decisions/${id}/analyse`), onError: (e: Error) => toast(e.message, 'error') })
  const [followTitle, setFollowTitle] = useState<string | null>(null)
  const follow = useMutation({ mutationFn: () => api.post(`/decisions/${id}/follow-up`, { title: followTitle }),
    onSuccess: () => { toast('Follow-up task created'); setFollowTitle(null); qc.invalidateQueries({ queryKey: ['decision', id] }); qc.invalidateQueries({ queryKey: ['tasks'] }) },
    onError: (e: Error) => toast(e.message, 'error') })
  const d = q.data
  const Block = ({ label, text }: { label: string; text?: string }) => text ? <section><SectionTitle>{label}</SectionTitle><p className="whitespace-pre-wrap text-[14px] text-ink-2">{text}</p></section> : null
  return (
    <Drawer open onClose={onClose} title={d?.title ?? 'Decision'} actions={d && <>
      <IconButton label="Edit" onClick={() => onEdit(d)}><Pencil className="size-4" /></IconButton>
      <IconButton label="Delete" onClick={() => setConfirm(true)}><Trash2 className="size-4" /></IconButton></>}>
      {q.isLoading ? <Loading /> : q.isError ? <ErrorState error={q.error} /> : (
        <div className="space-y-6">
          <blockquote className="border-l-2 border-accent pl-4 font-semibold text-[18px] leading-relaxed">{d.decision}</blockquote>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" icon={<Sparkles className="size-3.5" />} loading={analyse.isPending} onClick={() => analyse.mutate()}>Analyse</Button>
            <Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setFollowTitle(d.follow_up || `Follow up: ${d.title}`)}>Follow-up task</Button>
          </div>
          {followTitle !== null && <div className="flex gap-2"><Input autoFocus value={followTitle} onChange={e => setFollowTitle(e.target.value)} aria-label="Follow-up task title" />
            <Button variant="primary" disabled={!followTitle.trim()} loading={follow.isPending} onClick={() => follow.mutate()}>Create</Button></div>}
          {analyse.data && <section className="rounded-lg border border-accent/25 bg-accent-soft/40 p-4"><div className="mb-2 flex items-center gap-2 text-[12px] text-muted">Analysis · {analyse.data.model}</div>
            <div className="prose-nexus text-[13.5px]" dangerouslySetInnerHTML={{ __html: md(analyse.data.analysis) }} />
            {analyse.data.related.length > 0 && <p className="mt-2 text-[12px] text-muted">Compared with: {analyse.data.related.map((r: any) => `${r.ref_type} “${r.title}”`).join(', ')}</p>}</section>}
          <Meta items={[['Status', d.status], ['Review on', d.review_at ? date(d.review_at) : '—'], ['Decided', date(d.decided_at)], ['Project', d.project_id ? <Link className="text-accent hover:underline" to={`/projects/${d.project_id}`}>{pname(d.project_id) ?? `#${d.project_id}`}</Link> : '—'], ['Source', d.source]]} />
          <Block label="Context" text={d.context} />
          <Block label="Rationale" text={d.rationale} />
          {d.alternatives.length > 0 && <section><SectionTitle>Alternatives considered</SectionTitle><ul className="list-disc space-y-1 pl-5 text-[14px] text-ink-2">{d.alternatives.map((a: string, i: number) => <li key={i}>{a}</li>)}</ul></section>}
          <Block label="Risks" text={d.risks} />
          <Block label="Consequences" text={d.consequences} />
          <Block label="Outcome" text={d.outcome} />
          <Block label="Follow-up" text={d.follow_up} />
          {d.history.length > 0 && <section><SectionTitle>History</SectionTitle>
            <ol className="space-y-2 border-l border-line pl-4 text-[12.5px]">{[...d.history].reverse().map((h: any, i: number) => (
              <li key={i}><span className="text-muted">{date(h.at)}{h.note ? ` · ${h.note}` : ''}</span>
                {Object.entries(h.previous).map(([k, v]) => <div key={k} className="text-ink-2"><span className="text-muted">{k} was:</span> {Array.isArray(v) ? v.join(', ') : String(v ?? '—')}</div>)}</li>))}</ol>
          </section>}
          <section>
            <SectionTitle action={<button onClick={() => setLinking(true)} className="inline-flex items-center gap-1 text-[12.5px] text-accent-ink hover:underline"><Link2 className="size-3.5" />Link</button>}>Related</SectionTitle>
            {!d.related.length ? <p className="text-[13px] text-muted">No related records yet.</p> : <ul className="space-y-1.5 text-[13px]">{d.related.map((r: any) => (
              <li key={r.edge_id} className="flex items-center gap-2"><span className="w-28 font-mono text-[11px] text-muted">{r.rel}</span><Badge>{r.node.kind}</Badge>
                {hrefFor(r.node.ref_type, r.node.ref_id) ? <Link to={hrefFor(r.node.ref_type, r.node.ref_id)!} className="truncate hover:text-accent-ink">{r.node.label}</Link> : <span>{r.node.label}</span>}</li>))}</ul>}
          </section>
        </div>
      )}
      {linking && <LinkDialog from={{ type: 'decision', id }} onClose={() => { setLinking(false); qc.invalidateQueries({ queryKey: ['decision', id] }) }} />}
      <Confirm open={confirm} onClose={() => setConfirm(false)} onConfirm={() => del.mutate()} loading={del.isPending} title="Delete decision?">This permanently removes the decision from the log and the graph.</Confirm>
    </Drawer>
  )
}

export function LinkDialog({ from, onClose }: { from: { type: string; id: number }; onClose: () => void }) {
  const [q, setQ] = useState('')
  const [rel, setRel] = useState('RELATED_TO')
  const toast = useToast()
  const s = useQuery({ queryKey: ['suggest', q], queryFn: () => api.get('/search/suggest', { q }), enabled: q.length > 1 })
  const link = useMutation({ mutationFn: (x: any) => api.post('/graph/link-records', { source_type: from.type, source_id: from.id, target_type: x.ref_type, target_id: x.ref_id, rel }),
    onSuccess: () => { toast('Linked'); onClose() }, onError: (e: Error) => toast(e.message, 'error') })
  return (
    <Dialog open onClose={onClose} title="Link to…">
      <div className="space-y-4">
        <Field label="Relationship"><Select value={rel} onChange={e => setRel(e.target.value)}>{['RELATED_TO', 'SUPPORTS', 'REFERENCES', 'IMPLEMENTS', 'DEPENDS_ON', 'SUPERSEDES', 'CONFLICTS_WITH', 'DERIVED_FROM'].map(r => <option key={r}>{r}</option>)}</Select></Field>
        <Field label="Record"><Input autoFocus value={q} onChange={e => setQ(e.target.value)} placeholder="Search memories, tasks, documents, projects…" /></Field>
        <ul className="space-y-1">{s.data?.filter((x: any) => !(x.ref_type === from.type && x.ref_id === from.id)).map((x: any) => (
          <li key={`${x.ref_type}${x.ref_id}`}><button onClick={() => link.mutate(x)} className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-[13px] hover:bg-sunken"><Badge>{x.ref_type}</Badge>{x.title}</button></li>))}</ul>
      </div>
    </Dialog>
  )
}
