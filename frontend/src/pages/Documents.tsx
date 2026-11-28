import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, FileText, Link2, Search, Sparkles, Trash2, Upload } from 'lucide-react'
import { api, auth } from '../lib/api'
import { ago, hrefFor, md } from '../lib/format'
import { Badge, Button, Card, Confirm, Dialog, Drawer, EmptyState, ErrorState, Field, IconButton, Input, Loading, Meta, PageHeader,
  SectionTitle, Select, StatusBadge, TagInput, Toggle, useToast } from '../components/ui'

const ACCEPT = '.pdf,.docx,.txt,.md,.markdown,.csv,.json,.yaml,.yml,.html,.htm,.xml,.py,.ts,.tsx,.js,.sql,.log,.rst,.toml,.ini'
const kb = (n: number) => n > 1e6 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1e3))} KB`

export default function Documents() {
  const [params, setParams] = useSearchParams()
  const [upload, setUpload] = useState(false)
  const [f, setF] = useState({ q: '', category: '', project_id: '' })
  useEffect(() => { if (params.get('new')) { setUpload(true); setParams({}, { replace: true }) } }, [params, setParams])
  const q = useQuery({ queryKey: ['documents', f], queryFn: () => api.get('/documents', f) })
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const openId = params.get('open')
  return (
    <>
      <PageHeader eyebrow="Library" title="Documents" description="Upload files once; NEXUS extracts the text, chunks and embeds it locally, and links it into your projects and graph."
        actions={<Button variant="primary" icon={<Upload className="size-4" />} onClick={() => setUpload(true)}>Upload</Button>} />
      <div className="mb-5 flex flex-wrap gap-2">
        <div className="relative min-w-60 flex-1"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <Input className="pl-9" placeholder="Filter by title or text" value={f.q} onChange={e => setF({ ...f, q: e.target.value })} /></div>
        <Select className="w-40" value={f.category} onChange={e => setF({ ...f, category: e.target.value })} aria-label="Category"><option value="">All categories</option>{q.data?.categories?.map((c: string) => <option key={c}>{c}</option>)}</Select>
        <Select className="w-48" value={f.project_id} onChange={e => setF({ ...f, project_id: e.target.value })} aria-label="Project"><option value="">All projects</option>{projects.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select>
      </div>
      {q.isLoading ? <Loading /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data.items.length ? (
        <EmptyState icon={<FileText className="size-7" />} title="No documents yet" action={<Button variant="primary" onClick={() => setUpload(true)}>Upload a document</Button>}>
          PDF, Word, Markdown, text, CSV, JSON, HTML and code files are supported.
        </EmptyState>
      ) : (
        <Card pad={false}>
          <table className="w-full text-[13px]">
            <thead><tr className="border-b border-line text-left text-[12px] text-muted"><th className="px-5 py-2.5 font-medium">Title</th><th className="hidden px-3 font-medium md:table-cell">Category</th><th className="hidden px-3 font-medium md:table-cell">Size</th><th className="px-3 font-medium">Status</th><th className="px-5 text-right font-medium">Added</th></tr></thead>
            <tbody className="divide-y divide-line">
              {q.data.items.map((d: any) => (
                <tr key={d.id} onClick={() => setParams({ open: String(d.id) })} className="cursor-pointer hover:bg-sunken/40">
                  <td className="px-5 py-3"><div className="font-medium text-ink">{d.title}</div><div className="line-clamp-1 text-[12px] text-muted">{d.excerpt}</div></td>
                  <td className="hidden px-3 md:table-cell"><Badge>{d.category}</Badge></td>
                  <td className="hidden px-3 text-muted md:table-cell">{kb(d.size)}</td>
                  <td className="px-3"><StatusBadge status={d.status} />{d.allow_ai && <Badge tone="blue" className="ml-1">AI ok</Badge>}</td>
                  <td className="px-5 text-right text-muted">{ago(d.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      {upload && <UploadDialog onClose={() => setUpload(false)} projects={projects.data ?? []} />}
      {openId && <DocumentDrawer id={+openId} projects={projects.data ?? []} onClose={() => setParams({})} />}
    </>
  )
}

function UploadDialog({ onClose, projects }: { onClose: () => void; projects: any[] }) {
  const [files, setFiles] = useState<File[]>([])
  const [meta, setMeta] = useState({ category: 'general', project_id: '', privacy: 'internal', allow_ai: false, tags: [] as string[] })
  const [drag, setDrag] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const qc = useQueryClient()
  const toast = useToast()
  const send = useMutation({
    mutationFn: async () => {
      for (const file of files) {
        const fd = new FormData()
        fd.append('file', file); fd.append('category', meta.category); fd.append('privacy', meta.privacy)
        fd.append('allow_ai', String(meta.allow_ai)); fd.append('tags', JSON.stringify(meta.tags))
        if (meta.project_id) fd.append('project_id', meta.project_id)
        const d = await api.post('/documents', fd)
        if (d.status === 'failed') toast(`${file.name}: ${d.error}`, 'error')
      }
    },
    onSuccess: () => { toast(`${files.length} document${files.length > 1 ? 's' : ''} processed`); qc.invalidateQueries({ queryKey: ['documents'] }); onClose() },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <Dialog open onClose={onClose} title="Upload documents" wide
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!files.length} loading={send.isPending} onClick={() => send.mutate()}>Upload {files.length || ''}</Button></>}>
      <div className="space-y-4">
        <button type="button" onClick={() => input.current?.click()}
          onDragOver={e => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)}
          onDrop={e => { e.preventDefault(); setDrag(false); setFiles([...files, ...Array.from(e.dataTransfer.files)]) }}
          className={`flex w-full flex-col items-center rounded-lg border-2 border-dashed px-6 py-10 transition-colors ${drag ? 'border-accent bg-accent-soft/40' : 'border-line-strong/70 hover:border-accent/50'}`}>
          <Upload className="mb-2 size-6 text-accent" />
          <span className="text-[14px] font-medium">Drop files here or click to browse</span>
          <span className="text-[12px] text-muted">PDF, DOCX, Markdown, text, CSV, JSON, HTML, code · up to 20 MB each</span>
        </button>
        <input ref={input} type="file" multiple accept={ACCEPT} hidden onChange={e => setFiles([...files, ...Array.from(e.target.files ?? [])])} />
        {files.length > 0 && <ul className="space-y-1 text-[13px]">{files.map((f, i) => <li key={i} className="flex justify-between rounded bg-sunken px-3 py-1.5"><span className="truncate">{f.name}</span><span className="text-muted">{kb(f.size)}</span></li>)}</ul>}
        <div className="grid gap-4 md:grid-cols-3">
          <Field label="Category"><Input value={meta.category} onChange={e => setMeta({ ...meta, category: e.target.value })} /></Field>
          <Field label="Project"><Select value={meta.project_id} onChange={e => setMeta({ ...meta, project_id: e.target.value })}><option value="">None</option>{projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
          <Field label="Privacy"><Select value={meta.privacy} onChange={e => setMeta({ ...meta, privacy: e.target.value })}>{['public', 'internal', 'sensitive'].map(x => <option key={x}>{x}</option>)}</Select></Field>
          <Field label="Tags" className="md:col-span-3"><TagInput value={meta.tags} onChange={tags => setMeta({ ...meta, tags })} /></Field>
        </div>
        <Toggle checked={meta.allow_ai} onChange={v => setMeta({ ...meta, allow_ai: v })} label="Allow processing by external AI providers"
          hint="Off by default. Local providers (Ollama) can always read documents; cloud providers only see documents you allow here." />
      </div>
    </Dialog>
  )
}

function DocumentDrawer({ id, projects, onClose }: { id: number; projects: any[]; onClose: () => void }) {
  const q = useQuery({ queryKey: ['document', id], queryFn: () => api.get(`/documents/${id}`) })
  const qc = useQueryClient()
  const toast = useToast()
  const [confirm, setConfirm] = useState(false)
  const [linking, setLinking] = useState(false)
  const refresh = () => { qc.invalidateQueries({ queryKey: ['document', id] }); qc.invalidateQueries({ queryKey: ['documents'] }) }
  const patch = useMutation({ mutationFn: (b: any) => api.patch(`/documents/${id}`, b), onSuccess: () => { refresh(); toast('Saved') }, onError: (e: Error) => toast(e.message, 'error') })
  const extract = useMutation({ mutationFn: () => api.post(`/documents/${id}/extract-memories`), onSuccess: r => { refresh(); qc.invalidateQueries({ queryKey: ['memories'] }); toast(r.memories.length ? `${r.memories.length} memories extracted and queued for review` : 'Nothing durable found to remember') }, onError: (e: Error) => toast(e.message, 'error') })
  const tasks = useMutation({ mutationFn: () => api.post(`/documents/${id}/extract-tasks`),
    onSuccess: (r: any[]) => toast(r.length ? `${r.length} task(s) suggested. Approve them under Tasks` : 'No action items found'), onError: (e: Error) => toast(e.message, 'error') })
  const summarize = useMutation({ mutationFn: () => api.post(`/documents/${id}/summarize`), onSuccess: () => { refresh(); toast('Summary ready') }, onError: (e: Error) => toast(e.message, 'error') })
  const del = useMutation({ mutationFn: () => api.del(`/documents/${id}`), onSuccess: () => { toast('Document deleted'); qc.invalidateQueries({ queryKey: ['documents'] }); onClose() } })
  const download = async () => {
    const r = await fetch(`/api/documents/${id}/download`, { headers: { Authorization: `Bearer ${auth.token}` } })
    if (!r.ok) return toast((await r.json()).detail, 'error')
    const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = q.data.filename; a.click()
  }
  const d = q.data
  return (
    <Drawer open onClose={onClose} title={d?.title ?? 'Document'} actions={d && <>
      {d.path && <IconButton label="Download" onClick={download}><Download className="size-4" /></IconButton>}
      <IconButton label="Delete" onClick={() => setConfirm(true)}><Trash2 className="size-4" /></IconButton></>}>
      {q.isLoading ? <Loading /> : q.isError ? <ErrorState error={q.error} /> : (
        <div className="space-y-6">
          {d.error && <div className="rounded-md bg-bad-soft px-3 py-2 text-[13px] text-bad">{d.error}</div>}
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Project"><Select value={d.project_id ?? ''} onChange={e => patch.mutate({ project_id: e.target.value ? +e.target.value : null })}><option value="">None</option>{projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
            <Field label="Privacy"><Select value={d.privacy} onChange={e => patch.mutate({ privacy: e.target.value })}>{['public', 'internal', 'sensitive'].map(x => <option key={x}>{x}</option>)}</Select></Field>
            <Field label="Category"><Input defaultValue={d.category} onBlur={e => e.target.value !== d.category && patch.mutate({ category: e.target.value })} /></Field>
            <Field label="Tags"><TagInput value={d.tags} onChange={tags => patch.mutate({ tags })} /></Field>
          </div>
          <Toggle checked={d.allow_ai} onChange={v => patch.mutate({ allow_ai: v })} label="Allow external AI providers" hint="Required before a cloud model can summarise or read this document." />
          <Meta items={[['File', d.filename], ['Type', d.mime || '—'], ['Size', kb(d.size)], ['Source', d.source], ['Status', <StatusBadge status={d.status} />], ['Added', ago(d.created_at)]]} />
          <section>
            <SectionTitle action={<span className="flex gap-2"><Button size="sm" loading={tasks.isPending} disabled={!d.text} onClick={() => tasks.mutate()}>Extract tasks</Button><Button size="sm" loading={extract.isPending} disabled={!d.text} onClick={() => extract.mutate()}>Extract memories</Button><Button size="sm" icon={<Sparkles className="size-3.5" />} loading={summarize.isPending} disabled={!d.text} onClick={() => summarize.mutate()}>{d.summary ? 'Regenerate' : 'Summarise'}</Button></span>}>Summary</SectionTitle>
            {d.summary ? <div className="prose-nexus text-[13.5px]" dangerouslySetInnerHTML={{ __html: md(d.summary) }} /> : <p className="text-[13px] text-muted">No summary yet. Summaries use your default AI provider, and respect the privacy settings above.</p>}
          </section>
          <section>
            <SectionTitle action={<Button size="sm" icon={<Link2 className="size-3.5" />} onClick={() => setLinking(true)}>Link</Button>}>Linked to</SectionTitle>
            {!d.links.length ? <p className="text-[13px] text-muted">No links yet.</p> : <ul className="space-y-1.5 text-[13px]">{d.links.map((l: any) => (
              <li key={l.edge_id} className="flex items-center gap-2"><span className="w-28 font-mono text-[11px] text-muted">{l.rel}</span><Badge>{l.node.kind}</Badge>
                {hrefFor(l.node.ref_type, l.node.ref_id) ? <Link to={hrefFor(l.node.ref_type, l.node.ref_id)!} className="truncate hover:text-accent">{l.node.label}</Link> : <span>{l.node.label}</span>}</li>))}</ul>}
          </section>
          <section><SectionTitle>Extracted text</SectionTitle>
            <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-md bg-sunken p-4 font-sans text-[12.5px] leading-relaxed text-ink-2">{d.text ? d.text.slice(0, 20000) : '—'}{d.text?.length > 20000 && `\n\n… ${(d.text.length - 20000).toLocaleString()} more characters (all indexed for search)`}</pre>
          </section>
        </div>
      )}
      {linking && <LinkDialog docId={id} onClose={() => { setLinking(false); refresh() }} />}
      <Confirm open={confirm} onClose={() => setConfirm(false)} onConfirm={() => del.mutate()} loading={del.isPending} title="Delete document?">The file, its extracted text, embeddings and graph links are permanently removed.</Confirm>
    </Drawer>
  )
}

function LinkDialog({ docId, onClose }: { docId: number; onClose: () => void }) {
  const [q, setQ] = useState('')
  const [rel, setRel] = useState('REFERENCES')
  const [entity, setEntity] = useState('')
  const toast = useToast()
  const s = useQuery({ queryKey: ['suggest', q], queryFn: () => api.get('/search/suggest', { q }), enabled: q.length > 1 })
  const link = useMutation({ mutationFn: (b: any) => api.post(`/documents/${docId}/link`, { rel, ...b }), onSuccess: () => { toast('Linked'); onClose() }, onError: (e: Error) => toast(e.message, 'error') })
  return (
    <Dialog open onClose={onClose} title="Link document">
      <div className="space-y-4">
        <Field label="Relationship"><Select value={rel} onChange={e => setRel(e.target.value)}>{['REFERENCES', 'SUPPORTS', 'RELATED_TO', 'IMPLEMENTS', 'DERIVED_FROM', 'CONFLICTS_WITH', 'MENTIONS'].map(r => <option key={r}>{r}</option>)}</Select></Field>
        <Field label="Link to a record"><Input value={q} onChange={e => setQ(e.target.value)} placeholder="Search memories, projects, tasks…" /></Field>
        <ul className="space-y-1">{s.data?.filter((x: any) => !(x.ref_type === 'document' && x.ref_id === docId)).map((x: any) => (
          <li key={`${x.ref_type}${x.ref_id}`}><button onClick={() => link.mutate({ ref_type: x.ref_type, ref_id: x.ref_id })} className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-[13px] hover:bg-sunken"><Badge>{x.ref_type}</Badge>{x.title}</button></li>))}</ul>
        <div className="border-t border-line pt-4">
          <Field label="…or to a concept" hint="Creates the concept node if it does not exist."><div className="flex gap-2"><Input value={entity} onChange={e => setEntity(e.target.value)} placeholder="e.g. Pricing strategy" />
            <Button disabled={!entity.trim()} onClick={() => link.mutate({ entity_label: entity })}>Link</Button></div></Field>
        </div>
      </div>
    </Dialog>
  )
}
