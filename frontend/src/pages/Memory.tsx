import { useEffect, useState } from 'react'
import { useDebounced } from '../lib/format'
import { LinkDialog } from './Decisions'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Archive, ArchiveRestore, BadgeCheck, Brain, Check, GitMerge, Link2, Pencil, Pin, PinOff, Plus, Scissors, Search, Tag, Trash2, Upload, X } from 'lucide-react'
import { api } from '../lib/api'
import { ago, datetime, hrefFor } from '../lib/format'
import { Badge, Button, Card, Confirm, Dialog, MoreOptions, Drawer, EmptyState, ErrorState, Field, IconButton, Input, Loading, Meta,
  PageHeader, SectionTitle, Select, StatusBadge, Tabs, TagInput, Textarea, useToast } from '../components/ui'

export const LAYERS = ['semantic', 'episodic', 'procedural', 'project']
export const TYPES = ['fact', 'preference', 'context', 'knowledge', 'goal', 'decision', 'relationship', 'event', 'observation',
  'research', 'lesson', 'workflow', 'instruction', 'project', 'task', 'document', 'conversation']
const LAYER_HINT: Record<string, string> = {
  semantic: 'Facts, preferences, concepts', episodic: 'What happened: sessions, runs, completed work',
  procedural: 'How-to: workflows, instructions', project: 'Project objectives, requirements, context',
}

export default function MemoryPage() {
  const [params, setParams] = useSearchParams()
  const [tab, setTab] = useState<'browse' | 'consolidate'>('browse')
  const [filters, setFilters] = useState({ q: '', layer: '', type: '', status: '', category: '', sort: 'recent' })
  const [sel, setSel] = useState<number[]>([])
  const [editing, setEditing] = useState<any | null>(null)
  const openId = params.get('open')
  const [importing, setImporting] = useState(false)
  useEffect(() => { if (params.get('new')) { setEditing({}); setParams({}, { replace: true }) } }, [params, setParams])
  // ?status=proposed|needs_review from the Action Centre opens the browse list on that queue.
  useEffect(() => { const st = params.get('status'); if (st) { setFilters(f => ({ ...f, status: st })); setTab('browse'); setParams({}, { replace: true }) } }, [params, setParams])

  const stats = useQuery({ queryKey: ['memories', 'stats'], queryFn: () => api.get('/memory/stats') })
  const list = useQuery({ queryKey: ['memories', filters], queryFn: () => api.get('/memory', { ...filters, limit: 100 }) })
  const review = (stats.data?.by_status?.proposed ?? 0) + (stats.data?.by_status?.needs_review ?? 0)

  return (
    <div className="hud">
      <PageHeader eyebrow="Knowledge" title="Memory Centre"
        description="Search NEXUS memories, inspect their sources and review proposed changes."
        actions={<><Link to="/documents" className="hud-shortcut">Shared knowledge</Link>
          <Link to="/settings?tab=data" className="hud-shortcut">Export and retention</Link><Button icon={<Upload className="size-4" />} onClick={() => setImporting(true)}>Import</Button>
          <Button variant="primary" icon={<Plus className="size-4" />} onClick={() => setEditing({})}>Remember something</Button></>} />
      {importing && <ImportDialog onClose={() => setImporting(false)} />}

      <Tabs value={tab} onChange={setTab} tabs={[{ id: 'browse', label: 'Browse', count: stats.data ? stats.data.total - (stats.data.by_layer?.episodic ?? 0) : undefined }, { id: 'consolidate', label: 'Review & consolidate', count: review || undefined }]} />

      {tab === 'browse' ? (
        <>
          <div className="mb-4 flex flex-wrap gap-2">
            <div className="relative min-w-0 flex-[1_1_14rem]">
              <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
              <Input className="pl-9" aria-label="Search memory by title or content" placeholder="Filter by title or content" value={filters.q} onChange={e => setFilters(f => ({ ...f, q: e.target.value }))} />
            </div>
            <Select className="w-48" value={filters.layer} onChange={e => setFilters(f => ({ ...f, layer: e.target.value }))} aria-label="Kind">
              <option value="">Everything you saved</option><option value="semantic">Facts & preferences</option><option value="procedural">How-tos & instructions</option>
              <option value="project">Project context</option><option value="episodic">Claude conversations & activity history</option>
            </Select>
            <Select className="w-40" value={filters.category} onChange={e => setFilters(f => ({ ...f, category: e.target.value }))} aria-label="Category">
              <option value="">All categories</option>{stats.data?.categories?.map((c: string) => <option key={c} value={c}>{c} {stats.data.by_category?.[c] ? `(${stats.data.by_category[c]})` : ''}</option>)}
            </Select>
            <Select className="w-40" value={filters.status} onChange={e => setFilters(f => ({ ...f, status: e.target.value }))} aria-label="Status">
              <option value="">Active & pending</option>{['active', 'proposed', 'needs_review', 'archived'].map(t => <option key={t} value={t}>{t.replace('_', ' ')}</option>)}
            </Select>
            <Select className="w-36" value={filters.sort} onChange={e => setFilters(f => ({ ...f, sort: e.target.value }))} aria-label="Sort">
              {[['recent', 'Recently updated'], ['created', 'Newest'], ['importance', 'Importance'], ['confidence', 'Confidence'], ['title', 'Title']].map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
          </div>
          {sel.length > 0 && <BulkBar ids={sel} categories={stats.data?.categories ?? []} onDone={() => setSel([])} />}
          {list.isLoading ? <Loading /> : list.isError ? <ErrorState error={list.error} retry={() => list.refetch()} /> : !list.data.items.length ? (
            <EmptyState icon={<Brain className="size-7" />} title={filters.q || filters.category || filters.layer || filters.status ? 'Nothing matches these filters' : 'Nothing saved yet'}
              action={<Button variant="primary" onClick={() => setEditing({})}>Remember something</Button>}>
              Try “I prefer short answers with bullet points” or “Our launch date is 3 March”. NEXUS uses what you save here in every answer.
            </EmptyState>
          ) : (
            <Card pad={false}>
              <ul className="divide-y divide-line">
                {list.data.items.map((m: any) => (
                  <li key={m.id} className="flex items-stretch">
                    <label className="flex items-center pl-5" aria-label={`Select ${m.title}`}><input type="checkbox" className="accent-[#8b5cf6]" checked={sel.includes(m.id)} onChange={() => setSel(x => x.includes(m.id) ? x.filter(y => y !== m.id) : [...x, m.id])} /></label>
                    <button onClick={() => setParams({ open: String(m.id) })} className="grid min-w-0 flex-1 grid-cols-[1fr_auto] gap-4 px-4 py-3.5 text-left hover:bg-sunken/40">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          {m.pinned && <Pin className="size-3.5 shrink-0 text-accent" />}
                          <span className="truncate font-medium text-ink">{m.title}</span>
                          {m.status !== 'active' && <StatusBadge status={m.status} />}
                          {m.privacy === 'sensitive' && <Badge tone="red">sensitive</Badge>}
                        </div>
                        <div className="mt-0.5 line-clamp-1 text-[13px] text-muted">{m.content}</div>
                      </div>
                      <div className="flex flex-col items-end gap-1 text-[12px] text-muted">
                        <span className="flex gap-1"><Badge tone="cyan">{m.category}</Badge>{m.layer === 'episodic' && <Badge>history</Badge>}</span>
                        <span>{'●'.repeat(m.importance)}<span className="text-line-strong">{'●'.repeat(5 - m.importance)}</span> · {ago(m.updated_at)}</span>
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </>
      ) : <Consolidation open={id => setParams({ open: String(id) })} />}

      {openId && <MemoryDrawer id={+openId} onClose={() => setParams({})} onEdit={m => setEditing(m)} />}
      {editing && <MemoryEditor memory={editing} onClose={() => setEditing(null)} />}
    </div>
  )
}

export function MemoryEditor({ memory, onClose }: { memory: any; onClose: () => void }) {
  const isNew = !memory.id
  const [more, setMore] = useState(!isNew)  // editing shows everything; creating starts simple
  const [f, setF] = useState({ title: '', content: '', layer: 'semantic', type: 'fact', category: 'knowledge', tags: [] as string[], project_id: '', importance: 3,
    confidence: 1, privacy: 'internal', pinned: false, expires_at: '', ...memory, ...(memory.expires_at ? { expires_at: new Date(memory.expires_at).toLocaleDateString('en-CA') } : {}) })
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const stats = useQuery({ queryKey: ['memories', 'stats'], queryFn: () => api.get('/memory/stats') })
  const probe = useDebounced(`${f.title}\n${f.content}`, 600)
  const similar = useQuery({ queryKey: ['memory', 'similar', probe], queryFn: () => api.get('/memory/similar', { text: probe }), enabled: probe.trim().length > 25 })
  const dupes = (similar.data ?? []).filter((x: any) => x.id !== memory.id)
  const qc = useQueryClient()
  const toast = useToast()
  const save = useMutation({
    mutationFn: () => {
      // Title defaults to the first sentence so a new user only has to write one thing.
      const title = f.title.trim() || f.content.trim().split(/(?<=[.!?])\s|\n/)[0].slice(0, 120)
      const body = { title, content: f.content, layer: f.layer, type: f.type, category: (f.category || 'knowledge').trim().toLowerCase(), tags: f.tags, importance: +f.importance, confidence: +f.confidence,
        privacy: f.privacy, pinned: f.pinned, project_id: f.project_id ? +f.project_id : null, expires_at: f.expires_at ? new Date(`${f.expires_at}T23:59:59`).toISOString() : null }
      return isNew ? api.post('/memory', body) : api.patch(`/memory/${memory.id}`, { ...body, expected_updated_at: memory.updated_at })
    },
    onSuccess: (r: any) => { toast(isNew ? (r.possible_duplicates?.length ? `Stored. Note: similar to “${r.possible_duplicates[0].title}”` : 'Memory stored') : 'Memory updated'); qc.invalidateQueries({ queryKey: ['memories'] }); qc.invalidateQueries({ queryKey: ['memory'] }); onClose() },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  const set = (k: string) => (e: any) => setF((x: any) => ({ ...x, [k]: e.target.value }))
  return (
    <Dialog open onClose={onClose} title={isNew ? 'Remember something' : 'Edit memory'} wide
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" loading={save.isPending} disabled={!f.content.trim()} onClick={() => save.mutate()}>{isNew ? 'Remember' : 'Save changes'}</Button></>}>
      <div className="grid gap-4 md:grid-cols-2">
        <Field label="What should NEXUS remember?" className="md:col-span-2" hint="One fact, preference or piece of context. Passwords and API keys are removed automatically.">
          <Textarea autoFocus rows={4} value={f.content} onChange={set('content')} placeholder="e.g. I prefer short answers with bullet points" /></Field>
        <Field label="Project (optional)" className="md:col-span-2"><Select value={f.project_id ?? ''} onChange={set('project_id')}><option value="">Not tied to a project</option>{projects.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
        {dupes.length > 0 && <div className="rounded-md border border-amber/30 bg-amber-soft px-3 py-2 text-[12.5px] text-amber md:col-span-2">
          Similar memories already exist: {dupes.slice(0, 3).map((d: any) => `“${d.title}” (${Math.round(d.similarity * 100)}%)`).join(', ')}. Consider editing one of those instead.</div>}
        <MoreOptions open={more} onToggle={() => setMore(m => !m)} what="title, category, privacy, importance" className="md:col-span-2" />
        {more && <>
        <Field label="Title" hint="Shown in lists. Leave empty to use the first sentence." className="md:col-span-2"><Input value={f.title} onChange={set('title')} /></Field>
        <Field label="Category" hint="Pick one or type your own."><Input list="mem-cats" value={f.category} onChange={set('category')} />
          <datalist id="mem-cats">{(stats.data?.categories ?? []).map((c: string) => <option key={c} value={c} />)}</datalist></Field>
        <Field label="Layer" hint={LAYER_HINT[f.layer]}><Select value={f.layer} onChange={set('layer')}>{LAYERS.map(l => <option key={l}>{l}</option>)}</Select></Field>
        <Field label="Type"><Select value={f.type} onChange={set('type')}>{TYPES.map(t => <option key={t}>{t}</option>)}</Select></Field>
        <Field label="Privacy" hint="Sensitive memories are never sent to external AI providers."><Select value={f.privacy} onChange={set('privacy')}>{['public', 'internal', 'sensitive'].map(t => <option key={t}>{t}</option>)}</Select></Field>
        <Field label={`Importance · ${f.importance}/5`}><input type="range" min={1} max={5} value={f.importance} onChange={set('importance')} className="w-full accent-[#8b5cf6]" /></Field>
        <Field label={`Confidence · ${Math.round(f.confidence * 100)}%`}><input type="range" min={0} max={1} step={0.05} value={f.confidence} onChange={set('confidence')} className="w-full accent-[#8b5cf6]" /></Field>
        <Field label="Tags"><TagInput value={f.tags} onChange={tags => setF((x: any) => ({ ...x, tags }))} placeholder="Type and press Enter" /></Field>
        <Field label="Expires" hint="Optional. Expired memories are flagged as outdated."><Input type="date" value={f.expires_at ?? ''} onChange={set('expires_at')} /></Field>
        </>}
      </div>
    </Dialog>
  )
}

function MemoryDrawer({ id, onClose, onEdit }: { id: number; onClose: () => void; onEdit: (m: any) => void }) {
  const q = useQuery({ queryKey: ['memory', id], queryFn: () => api.get(`/memory/${id}`) })
  const qc = useQueryClient()
  const toast = useToast()
  const [confirm, setConfirm] = useState(false)
  const [linking, setLinking] = useState(false)
  const done = (msg: string) => () => { toast(msg); qc.invalidateQueries({ queryKey: ['memories'] }); qc.invalidateQueries({ queryKey: ['memory', id] }) }
  const patch = useMutation({ mutationFn: (b: any) => api.patch(`/memory/${id}`, b), onSuccess: done('Updated'), onError: (e: Error) => toast(e.message, 'error') })
  const approve = useMutation({ mutationFn: () => api.post(`/memory/${id}/approve`), onSuccess: done('Approved — now part of the shared brain') })
  const del = useMutation({ mutationFn: () => api.del(`/memory/${id}`), onSuccess: () => { done('Memory deleted')(); onClose() } })
  const [splitting, setSplitting] = useState(false)
  const m = q.data
  return (
    <Drawer open onClose={onClose} title={m?.title ?? 'Memory'} actions={m && <>
      <IconButton label={m.pinned ? 'Unpin' : 'Pin'} onClick={() => patch.mutate({ pinned: !m.pinned })}>{m.pinned ? <PinOff className="size-4" /> : <Pin className="size-4" />}</IconButton>
      <IconButton label={m.verified ? 'Mark unverified' : 'Mark verified'} onClick={() => patch.mutate({ verified: !m.verified })}><BadgeCheck className={m.verified ? 'size-4 text-ok' : 'size-4'} /></IconButton>
      <IconButton label="Edit" onClick={() => onEdit(m)}><Pencil className="size-4" /></IconButton>
      <IconButton label="Split into several memories" onClick={() => setSplitting(true)}><Scissors className="size-4" /></IconButton>
      {m.status !== 'archived' ? <IconButton label="Archive" onClick={() => patch.mutate({ status: 'archived' })}><Archive className="size-4" /></IconButton>
        : <IconButton label="Restore" onClick={() => patch.mutate({ status: 'active' })}><ArchiveRestore className="size-4" /></IconButton>}
      <IconButton label="Delete" onClick={() => setConfirm(true)}><Trash2 className="size-4" /></IconButton>
    </>}>
      {q.isLoading ? <Loading /> : q.isError ? <ErrorState error={q.error} /> : (
        <div className="space-y-6">
          {['proposed', 'needs_review'].includes(m.status) && (
            <div className="flex items-center justify-between gap-3 rounded-md border border-amber/30 bg-amber-soft/60 px-3.5 py-2.5 text-[13px]">
              <span>{m.status === 'proposed' ? `Proposed by ${m.created_by}. Agents will not use it until you approve.` : 'Flagged for review (possible conflict).'}</span>
              <Button size="sm" variant="primary" icon={<Check className="size-3.5" />} onClick={() => approve.mutate()}>Approve</Button>
            </div>
          )}
          <p className="whitespace-pre-wrap text-[14px] leading-relaxed text-ink-2">{m.content}</p>
          <div className="flex flex-wrap gap-1.5">{m.tags.map((t: string) => <Badge key={t}>#{t}</Badge>)}</div>
          <Meta items={[['Category', <Badge tone="cyan">{m.category}</Badge>], ['Layer', m.layer], ['Type', m.type], ['Status', <StatusBadge status={m.status} />],
            ['Verified', m.verified ? <Badge tone="green">verified by you</Badge> : 'not yet'], ['Used by agents', m.usage.runs ? `${m.usage.runs} run(s), last ${ago(m.usage.last_used)}` : 'not yet'], ['Importance', `${m.importance}/5`],
            ['Confidence', `${Math.round(m.confidence * 100)}%`], ['Privacy', m.privacy],
            ['Project', m.project ? <Link className="text-accent hover:underline" to={`/projects/${m.project.id}`}>{m.project.name}</Link> : '—'],
            ['Created', `${datetime(m.created_at)} by ${m.created_by}`], ['Updated', datetime(m.updated_at)], ['Expires', m.expires_at ? datetime(m.expires_at) : 'never']]} />
          <section>
            <SectionTitle>Why NEXUS knows this</SectionTitle>
            <ul className="space-y-1.5 text-[13px]">
              {m.sources.map((s: any) => (
                <li key={s.id} className="flex items-center gap-2"><Badge tone="blue">{s.source_type}</Badge>
                  {hrefFor(s.source_type, s.source_id) ? <Link className="text-accent hover:underline" to={hrefFor(s.source_type, s.source_id)!}>{s.source_type} #{s.source_id}</Link> : null}
                  <span className="text-muted">{s.detail}</span><span className="ml-auto text-[12px] text-muted">{ago(s.created_at)}</span></li>
              ))}
            </ul>
          </section>
          <section>
            <SectionTitle action={<span className="flex gap-3"><button onClick={() => setLinking(true)} className="inline-flex items-center gap-1 text-[12.5px] text-accent-ink hover:underline"><Link2 className="size-3.5" />Link</button>{m.node_id && <Link to={`/graph?focus=${m.node_id}`} className="text-[12.5px] text-accent-ink hover:underline">Open in graph</Link>}</span>}>Connections</SectionTitle>
            {!m.related.length ? <p className="text-[13px] text-muted">Not connected to anything yet.</p> : (
              <ul className="space-y-1.5 text-[13px]">
                {m.related.map((r: any, i: number) => (
                  <li key={i} className="flex items-center gap-2">
                    <span className="w-28 shrink-0 font-mono text-[11px] text-muted">{r.direction === 'out' ? '→' : '←'} {r.rel}</span>
                    <Badge>{r.node.kind}</Badge>
                    {hrefFor(r.node.ref_type, r.node.ref_id) ? <Link className="truncate hover:text-accent" to={hrefFor(r.node.ref_type, r.node.ref_id)!}>{r.node.label}</Link> : <span className="truncate">{r.node.label}</span>}
                  </li>
                ))}
              </ul>
            )}
          </section>
          {m.similar?.length > 0 && <section>
            <SectionTitle>Related memories</SectionTitle>
            <ul className="space-y-1.5 text-[13px]">{m.similar.map((x: any) => (
              <li key={x.id} className="flex items-center gap-2"><Link to={`/memory?open=${x.id}`} className="truncate hover:text-accent-ink">{x.title}</Link><Badge tone="cyan">{x.category}</Badge><span className="ml-auto text-[12px] text-muted">{Math.round(x.similarity * 100)}% similar</span></li>))}</ul>
          </section>}
          {m.versions.length > 0 && (
            <section>
              <SectionTitle>History</SectionTitle>
              <ol className="space-y-3 border-l border-line pl-4 text-[13px]">
                {m.versions.map((v: any) => (
                  <li key={v.id}><div className="text-[12px] text-muted">{datetime(v.changed_at)} · replaced by {v.changed_by}</div>
                    <div className="font-medium">{v.title}</div><div className="line-clamp-3 text-ink-2">{v.content}</div></li>
                ))}
              </ol>
            </section>
          )}
        </div>
      )}
      {linking && <LinkDialog from={{ type: 'memory', id }} onClose={() => { setLinking(false); qc.invalidateQueries({ queryKey: ['memory', id] }) }} />}
      {splitting && m && <SplitDialog m={m} onClose={() => setSplitting(false)} />}
      <Confirm open={confirm} onClose={() => setConfirm(false)} onConfirm={() => del.mutate()} loading={del.isPending} title="Delete memory?">
        This permanently removes the memory, its history, sources and graph connections. Archive it instead if you may need it later.
      </Confirm>
    </Drawer>
  )
}

function Consolidation({ open }: { open: (id: number) => void }) {
  const q = useQuery({ queryKey: ['memories', 'consolidation'], queryFn: () => api.get('/memory/consolidation') })
  const qc = useQueryClient()
  const toast = useToast()
  const after = (msg: string) => () => { toast(msg); qc.invalidateQueries({ queryKey: ['memories'] }) }
  const merge = useMutation({ mutationFn: (p: any) => api.post('/memory/merge', p), onSuccess: after('Merged — the older copy is archived and marked as superseded') })
  const conflict = useMutation({ mutationFn: (p: any) => api.post('/memory/conflict', p), onSuccess: after('Flagged as conflicting') })
  const approve = useMutation({ mutationFn: (id: number) => api.post(`/memory/${id}/approve`), onSuccess: after('Approved') })
  const reject = useMutation({ mutationFn: (id: number) => api.post(`/memory/${id}/reject`), onSuccess: after('Rejected') })
  if (q.isLoading) return <Loading label="Analysing memory" />
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />
  const d = q.data
  const Pair = ({ p, actions }: { p: any; actions: React.ReactNode }) => (
    <li className="grid gap-3 py-3 md:grid-cols-[1fr_1fr_auto] md:items-center">
      {[p.a, p.b].map((x: any) => (
        <button key={x.id} onClick={() => open(x.id)} className="min-w-0 rounded-md border border-line bg-canvas px-3 py-2 text-left hover:border-line-strong">
          <div className="truncate text-[13px] font-medium">{x.title}</div><div className="line-clamp-2 text-[12px] text-muted">{x.content}</div>
        </button>
      ))}
      <div className="flex items-center gap-1.5"><Badge>{Math.round(p.similarity * 100)}% similar</Badge>{actions}</div>
    </li>
  )
  const nothing = !d.duplicates.length && !d.conflicts.length && !d.needs_confirmation.length && !d.outdated.length && !d.related.length
  return (
    <div className="space-y-5">
      {nothing && <EmptyState icon={<Check className="size-7" />} title="Memory is in good shape">No duplicates, conflicts or pending items found.</EmptyState>}
      {d.needs_confirmation.length > 0 && <Card><SectionTitle>Needs your confirmation</SectionTitle><ul className="divide-y divide-line">
        {d.needs_confirmation.map((m: any) => (
          <li key={m.id} className="flex items-center justify-between gap-3 py-2.5">
            <button onClick={() => open(m.id)} className="min-w-0 text-left"><div className="truncate text-[13.5px] font-medium hover:text-accent">{m.title}</div><div className="truncate text-[12px] text-muted">{m.content}</div></button>
            <div className="flex gap-1.5">{m.status === 'proposed' && <Button size="sm" variant="ghost" icon={<X className="size-3.5" />} onClick={() => reject.mutate(m.id)}>Reject</Button>}
              <Button size="sm" variant="primary" icon={<Check className="size-3.5" />} onClick={() => approve.mutate(m.id)}>Approve</Button></div>
          </li>))}
      </ul></Card>}
      {d.duplicates.length > 0 && <Card><SectionTitle>Likely duplicates</SectionTitle><ul className="divide-y divide-line">
        {d.duplicates.map((p: any) => <Pair key={`${p.a.id}-${p.b.id}`} p={p} actions={<Button size="sm" icon={<GitMerge className="size-3.5" />} onClick={() => merge.mutate({ a_id: p.a.id, b_id: p.b.id })}>Merge</Button>} />)}
      </ul></Card>}
      {d.conflicts.length > 0 && <Card><SectionTitle>Possible conflicts</SectionTitle><p className="-mt-1 mb-2 text-[12.5px] text-muted">Same subject, different content. NEXUS never overwrites these automatically.</p><ul className="divide-y divide-line">
        {d.conflicts.map((p: any) => <Pair key={`${p.a.id}-${p.b.id}`} p={p} actions={<>
          <Button size="sm" onClick={() => conflict.mutate({ a_id: p.a.id, b_id: p.b.id })}>Flag</Button>
          <Button size="sm" icon={<GitMerge className="size-3.5" />} onClick={() => merge.mutate({ a_id: p.a.id, b_id: p.b.id })}>Keep first</Button></>} />)}
      </ul></Card>}
      {d.outdated.length > 0 && <Card><SectionTitle>Possibly outdated</SectionTitle><ul className="divide-y divide-line">
        {d.outdated.map((m: any) => <li key={m.id} className="py-2"><button onClick={() => open(m.id)} className="text-[13.5px] hover:text-accent">{m.title}</button> <span className="text-[12px] text-muted">· updated {ago(m.updated_at)}</span></li>)}
      </ul></Card>}
      {d.related.length > 0 && <Card><SectionTitle>Related memories</SectionTitle><ul className="divide-y divide-line">
        {d.related.slice(0, 15).map((p: any) => <Pair key={`${p.a.id}-${p.b.id}`} p={p} actions={null} />)}
      </ul></Card>}
    </div>
  )
}

function BulkBar({ ids, categories, onDone }: { ids: number[]; categories: string[]; onDone: () => void }) {
  const qc = useQueryClient()
  const toast = useToast()
  const [val, setVal] = useState('')
  const [confirm, setConfirm] = useState(false)
  const run = useMutation({ mutationFn: (b: any) => api.post('/memory/bulk', { ids, ...b }), onSuccess: r => { toast(`Updated ${r.updated} memories`); qc.invalidateQueries({ queryKey: ['memories'] }); onDone() }, onError: (e: Error) => toast(e.message, 'error') })
  return (
    <div className="mb-3 flex flex-wrap items-center gap-2 rounded-lg border border-accent/30 bg-accent-soft px-4 py-2 text-[13px]">
      <span className="font-medium">{ids.length} selected</span>
      <Button size="sm" onClick={() => run.mutate({ action: 'approve' })} icon={<Check className="size-3.5" />}>Approve</Button>
      <Button size="sm" onClick={() => run.mutate({ action: 'pin' })} icon={<Pin className="size-3.5" />}>Pin</Button>
      <Button size="sm" onClick={() => run.mutate({ action: 'archive' })} icon={<Archive className="size-3.5" />}>Archive</Button>
      <Input className="h-7 w-36 text-[12.5px]" list="bulk-cats" placeholder="category or tag" value={val} onChange={e => setVal(e.target.value)} />
      <datalist id="bulk-cats">{categories.map(c => <option key={c} value={c} />)}</datalist>
      <Button size="sm" disabled={!val.trim()} onClick={() => run.mutate({ action: 'categorise', value: val })}>Set category</Button>
      <Button size="sm" disabled={!val.trim()} icon={<Tag className="size-3.5" />} onClick={() => run.mutate({ action: 'tag', value: val })}>Add tag</Button>
      <Button size="sm" variant="danger" icon={<Trash2 className="size-3.5" />} onClick={() => setConfirm(true)}>Delete</Button>
      <button className="ml-auto text-muted hover:text-ink" onClick={onDone} aria-label="Clear selection"><X className="size-4" /></button>
      <Confirm open={confirm} onClose={() => setConfirm(false)} onConfirm={() => { setConfirm(false); run.mutate({ action: 'delete' }) }} title={`Delete ${ids.length} memories?`}>They are permanently removed with their history and graph links.</Confirm>
    </div>
  )
}

function SplitDialog({ m, onClose }: { m: any; onClose: () => void }) {
  const [parts, setParts] = useState<string[]>(() => { const p = m.content.split(/\n\s*\n|(?<=[.!?])\s+(?=[A-Z])/).map((x: string) => x.trim()).filter(Boolean); return p.length >= 2 ? p : [m.content, ''] })
  const qc = useQueryClient()
  const toast = useToast()
  const split = useMutation({ mutationFn: () => api.post(`/memory/${m.id}/split`, { parts: parts.filter(p => p.trim()).map(content => ({ content })) }),
    onSuccess: (r: any[]) => { toast(`Split into ${r.length} memories; the original is archived`); qc.invalidateQueries({ queryKey: ['memories'] }); qc.invalidateQueries({ queryKey: ['memory'] }); onClose() },
    onError: (e: Error) => toast(e.message, 'error') })
  return (
    <Dialog open onClose={onClose} title="Split memory" wide
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={parts.filter(p => p.trim()).length < 2} loading={split.isPending} onClick={() => split.mutate()}>Split</Button></>}>
      <div className="space-y-3">
        <p className="text-[13px] text-muted">Each part becomes its own memory with the same category, project and sources. The original is archived, not deleted.</p>
        {parts.map((p, i) => <div key={i} className="flex gap-2"><Textarea rows={2} value={p} aria-label={`Part ${i + 1}`} onChange={e => setParts(ps => ps.map((x, j) => j === i ? e.target.value : x))} />
          <IconButton label="Remove part" onClick={() => setParts(ps => ps.filter((_, j) => j !== i))}><X className="size-4" /></IconButton></div>)}
        <Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setParts(ps => [...ps, ''])}>Add part</Button>
      </div>
    </Dialog>
  )
}

function ImportDialog({ onClose }: { onClose: () => void }) {
  const [format, setFormat] = useState<'markdown' | 'json' | 'csv' | 'text'>('markdown')
  const [data, setData] = useState('')
  const [source, setSource] = useState('pasted notes')
  const [projectId, setProjectId] = useState('')
  const [keep, setKeep] = useState<boolean[]>([])
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const qc = useQueryClient()
  const toast = useToast()
  const preview = useMutation({ mutationFn: () => api.post('/memory/import/preview', { format, data }),
    onSuccess: r => setKeep(r.items.map((it: any) => !it.duplicate)), onError: (e: Error) => toast(e.message, 'error') })
  const run = useMutation({
    mutationFn: () => api.post('/memory/import', { items: preview.data.items.filter((_: any, i: number) => keep[i]), source, project_id: projectId ? +projectId : undefined }),
    onSuccess: r => { toast(`Imported ${r.created} memories`); qc.invalidateQueries({ queryKey: ['memories'] }); onClose() }, onError: (e: Error) => toast(e.message, 'error') })
  const file = async (f?: File) => {
    if (!f) return
    if (f.size > 400_000) { toast('That file is over 400 KB. Upload it under Documents instead', 'error'); return }
    setData(await f.text()); setSource(f.name)
    const ext = f.name.split('.').pop()?.toLowerCase()
    setFormat(ext === 'json' ? 'json' : ext === 'csv' ? 'csv' : ext === 'md' || ext === 'markdown' ? 'markdown' : 'text')
  }
  const items = preview.data?.items ?? []
  return (
    <Dialog open onClose={onClose} title="Import memories" wide
      footer={!preview.data ? <><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!data.trim()} loading={preview.isPending} onClick={() => preview.mutate()}>Preview</Button></>
        : <><Button variant="ghost" onClick={() => preview.reset()}>Back</Button><Button variant="primary" disabled={!keep.some(Boolean)} loading={run.isPending} onClick={() => run.mutate()}>Import {keep.filter(Boolean).length}</Button></>}>
      {!preview.data ? (
        <div className="space-y-4">
          <p className="text-[13px] text-muted">Bring in exported notes. Markdown is split at headings, text at blank lines, JSON and CSV by row (a “content”, “text” or “note” column). You review every item before anything is stored, and existing memories are never overwritten.</p>
          <div className="grid gap-3 md:grid-cols-3">
            <Field label="Format"><Select value={format} onChange={e => setFormat(e.target.value as any)}>{['markdown', 'text', 'json', 'csv'].map(x => <option key={x}>{x}</option>)}</Select></Field>
            <Field label="Source label" hint="Kept as provenance on each memory."><Input value={source} onChange={e => setSource(e.target.value)} /></Field>
            <Field label="Project"><Select value={projectId} onChange={e => setProjectId(e.target.value)}><option value="">No project</option>{projects.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
          </div>
          <input type="file" accept=".md,.markdown,.txt,.json,.csv" aria-label="Choose a file" onChange={e => file(e.target.files?.[0])} className="text-[13px] text-muted file:mr-3 file:rounded-md file:border file:border-line file:bg-raised file:px-3 file:py-1.5 file:text-ink" />
          <Textarea rows={10} value={data} onChange={e => setData(e.target.value)} placeholder="…or paste here" aria-label="Content to import" />
        </div>
      ) : (
        <div className="space-y-3">
          <p className="text-[13px] text-muted">{items.length} item(s) found{preview.data.duplicates ? `; ${preview.data.duplicates} look like memories you already have and are unticked` : ''}.</p>
          <ul className="max-h-[50vh] divide-y divide-line overflow-y-auto rounded-lg border border-line">
            {items.map((it: any, i: number) => (
              <li key={i} className="flex gap-3 px-3 py-2.5">
                <input type="checkbox" checked={keep[i] ?? false} onChange={e => setKeep(k => k.map((x, j) => j === i ? e.target.checked : x))} aria-label={`Import ${it.title}`} className="mt-1 accent-[#8b5cf6]" />
                <div className="min-w-0 flex-1">
                  <div className="text-[13.5px] font-medium">{it.title}</div>
                  <div className="line-clamp-2 text-[12.5px] text-ink-2">{it.content}</div>
                  {it.duplicate && <div className="mt-1 text-[12px] text-amber">Similar to <Link to={`/memory?open=${it.duplicate.id}`} className="underline">{it.duplicate.title}</Link> ({Math.round(it.duplicate.similarity * 100)}%)</div>}
                </div>
              </li>))}
          </ul>
        </div>
      )}
    </Dialog>
  )
}
