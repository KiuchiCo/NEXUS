import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, RefreshCw, Server, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { ago } from '../lib/format'
import { Badge, Button, Card, Confirm, Dialog, EmptyState, ErrorState, Field, Input, Loading, PageHeader, Select, StatusBadge, Tabs,
  Textarea, Toggle, useToast } from '../components/ui'

export default function Connections() {
  const [tab, setTab] = useState<'integrations' | 'mcp' | 'tools'>('integrations')
  return (
    <>
      <PageHeader eyebrow="Integrations" title="Connections" description="External services, MCP servers and the tool registry. A connection is only marked connected after NEXUS has verified it against the real service." />
      <Tabs value={tab} onChange={setTab} tabs={[{ id: 'integrations', label: 'Integrations' }, { id: 'mcp', label: 'MCP servers' }, { id: 'tools', label: 'Tool registry' }]} />
      {tab === 'integrations' ? <Integrations /> : tab === 'mcp' ? <Mcp /> : <ToolRegistry />}
    </>
  )
}

function Integrations() {
  const catalog = useQuery({ queryKey: ['integrations', 'catalog'], queryFn: () => api.get('/integrations/catalog') })
  const list = useQuery({ queryKey: ['integrations'], queryFn: () => api.get('/integrations') })
  const [adding, setAdding] = useState<string | null>(null)
  const [removing, setRemoving] = useState<any>(null)
  const qc = useQueryClient()
  const toast = useToast()
  const refresh = () => qc.invalidateQueries({ queryKey: ['integrations'] })
  const verify = useMutation({ mutationFn: (id: number) => api.post(`/integrations/${id}/verify`), onSuccess: i => { refresh(); toast(i.status === 'connected' ? 'Connected' : i.last_error, i.status === 'connected' ? 'ok' : 'error') } })
  const sync = useMutation({ mutationFn: (id: number) => api.post(`/integrations/${id}/sync`), onSuccess: r => { refresh(); toast(`Synced ${r.synced} items`) }, onError: (e: Error) => toast(e.message, 'error') })
  const remove = useMutation({ mutationFn: (id: number) => api.del(`/integrations/${id}`), onSuccess: () => { refresh(); setRemoving(null); toast('Disconnected and credentials deleted') } })
  if (catalog.isLoading || list.isLoading) return <Loading />
  if (list.isError) return <ErrorState error={list.error} />
  return (
    <div className="space-y-8">
      {list.data.length > 0 && (
        <Card pad={false}><ul className="divide-y divide-line">
          {list.data.map((i: any) => (
            <li key={i.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2 font-medium">{i.name}<StatusBadge status={i.status} /></div>
                <div className="text-[12.5px] text-muted">{i.label}{i.config.account ? ` · ${i.config.account}` : ''}{i.last_sync_at ? ` · synced ${ago(i.last_sync_at)}` : ''}</div>
                {i.last_error && <div className="mt-0.5 text-[12.5px] text-bad">{i.last_error}</div>}
              </div>
              <Button size="sm" loading={verify.isPending && verify.variables === i.id} onClick={() => verify.mutate(i.id)}>Test</Button>
              {i.can_sync && <Button size="sm" icon={<RefreshCw className="size-3.5" />} disabled={i.status !== 'connected'} loading={sync.isPending && sync.variables === i.id} onClick={() => sync.mutate(i.id)}>Sync</Button>}
              <Button size="sm" variant="ghost" icon={<Trash2 className="size-3.5" />} onClick={() => setRemoving(i)}>Disconnect</Button>
            </li>
          ))}
        </ul></Card>
      )}
      <div>
        <h2 className="mb-3 text-[15px] font-semibold">Available</h2>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {Object.entries(catalog.data ?? {}).map(([kind, c]: any) => (
            <Card key={kind} className="flex flex-col">
              <div className="mb-1 flex items-center justify-between"><span className="font-medium">{c.label}</span>{c.can_sync ? <Badge tone="blue">sync</Badge> : <Badge>verify only</Badge>}</div>
              <p className="flex-1 text-[12.5px] text-muted">{c.help}</p>
              <Button size="sm" className="mt-3 self-start" icon={<Plus className="size-3.5" />} onClick={() => setAdding(kind)}>Connect</Button>
            </Card>
          ))}
        </div>
      </div>
      {adding && <ConnectDialog kind={adding} spec={catalog.data[adding]} onClose={() => { setAdding(null); refresh() }} />}
      <Confirm open={!!removing} onClose={() => setRemoving(null)} onConfirm={() => remove.mutate(removing.id)} loading={remove.isPending} title={`Disconnect ${removing?.name}?`} confirmLabel="Disconnect">
        The stored credentials are deleted. Documents already synced stay in NEXUS.
      </Confirm>
    </div>
  )
}

function ConnectDialog({ kind, spec, onClose }: { kind: string; spec: any; onClose: () => void }) {
  const [creds, setCreds] = useState<Record<string, string>>({})
  const [config, setConfig] = useState<Record<string, string>>({})
  const toast = useToast()
  const save = useMutation({
    mutationFn: () => api.post('/integrations', { kind, credentials: creds, config: { ...config, ...(config.repos ? { repos: config.repos.split(',').map(s => s.trim()).filter(Boolean) } : {}) } }),
    onSuccess: i => { toast(i.status === 'connected' ? `${spec.label} connected` : `Saved, but verification failed: ${i.last_error}`, i.status === 'connected' ? 'ok' : 'error'); onClose() },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <Dialog open onClose={onClose} title={`Connect ${spec.label}`}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" loading={save.isPending} onClick={() => save.mutate()}>Connect & verify</Button></>}>
      <div className="space-y-4">
        <p className="text-[13px] text-muted">{spec.help}</p>
        {spec.config.map((k: string) => <Field key={k} label={k.replace('_', ' ')} hint={k === 'repos' ? 'Optional, comma separated owner/repo. Empty = 10 most recently updated.' : undefined}><Input value={config[k] ?? ''} onChange={e => setConfig({ ...config, [k]: e.target.value })} /></Field>)}
        {spec.credentials.map((k: string) => <Field key={k} label={k.replace('_', ' ')} hint="Encrypted at rest. Never shown again or sent back to the browser."><Input type="password" autoComplete="off" value={creds[k] ?? ''} onChange={e => setCreds({ ...creds, [k]: e.target.value })} /></Field>)}
      </div>
    </Dialog>
  )
}

function Mcp() {
  const list = useQuery({ queryKey: ['mcp'], queryFn: () => api.get('/mcp') })
  const [adding, setAdding] = useState(false)
  const qc = useQueryClient()
  const toast = useToast()
  const refresh = () => { qc.invalidateQueries({ queryKey: ['mcp'] }); qc.invalidateQueries({ queryKey: ['tools'] }) }
  const test = useMutation({ mutationFn: (id: number) => api.post(`/mcp/${id}/test`), onSuccess: s => { refresh(); toast(s.status === 'connected' ? `Connected · ${s.tools.length} tools discovered` : s.last_error, s.status === 'connected' ? 'ok' : 'error') } })
  const patch = useMutation({ mutationFn: ({ id, body }: any) => api.patch(`/mcp/${id}`, body), onSuccess: refresh, onError: (e: Error) => toast(e.message, 'error') })
  const del = useMutation({ mutationFn: (id: number) => api.del(`/mcp/${id}`), onSuccess: refresh })
  if (list.isLoading) return <Loading />
  if (list.isError) return <ErrorState error={list.error} />
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3"><p className="max-w-2xl text-[13px] text-muted">Connect MCP servers to give agents new tools. New servers start disabled; NEXUS contacts a server only when you test it, and discovered tools require approval until you change that in the tool registry. To let external AI tools use NEXUS itself, create an access token in Settings → Access tokens.</p>
        <Button variant="primary" icon={<Plus className="size-4" />} onClick={() => setAdding(true)}>Add server</Button></div>
      {!list.data.length ? <EmptyState icon={<Server className="size-7" />} title="No MCP servers">Add a Model Context Protocol server (stdio command or streamable HTTP URL).</EmptyState> : list.data.map((s: any) => (
        <Card key={s.id}>
          <div className="flex flex-wrap items-center gap-3">
            <div className="min-w-0 flex-1"><div className="flex items-center gap-2 font-medium">{s.name}<StatusBadge status={s.status} /><Badge>{s.transport}</Badge></div>
              <code className="text-[12px] text-muted">{s.transport === 'stdio' ? `${s.command} ${s.args.join(' ')}` : s.url}</code>
              {s.last_error && <div className="mt-1 text-[12.5px] text-bad">{s.last_error}</div>}</div>
            <Toggle checked={s.enabled} onChange={v => patch.mutate({ id: s.id, body: { enabled: v } })} label="Enabled" />
            <Button size="sm" loading={test.isPending && test.variables === s.id} onClick={() => test.mutate(s.id)}>Test & discover</Button>
            <Button size="sm" variant="ghost" icon={<Trash2 className="size-3.5" />} onClick={() => del.mutate(s.id)}>Remove</Button>
          </div>
          {s.tools.length > 0 && <div className="mt-3 flex flex-wrap gap-1.5 border-t border-line pt-3">{s.tools.map((t: any) => <Badge key={t.id} tone={t.enabled ? 'blue' : 'neutral'}>{t.name}</Badge>)}</div>}
        </Card>
      ))}
      {adding && <McpDialog onClose={() => { setAdding(false); refresh() }} />}
    </div>
  )
}

function McpDialog({ onClose }: { onClose: () => void }) {
  const [f, setF] = useState({ name: '', transport: 'stdio', command: '', args: '', url: '', env: '' })
  const toast = useToast()
  const save = useMutation({
    mutationFn: () => {
      const env = Object.fromEntries(f.env.split('\n').map(l => l.trim()).filter(Boolean).map(l => [l.split('=')[0], l.split('=').slice(1).join('=')]))
      return api.post('/mcp', { name: f.name, transport: f.transport, command: f.command || null, args: f.args.split(' ').filter(Boolean), url: f.url || null, env })
    },
    onSuccess: () => { toast('Server added (disabled). Test it to discover tools.'); onClose() }, onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <Dialog open onClose={onClose} title="Add MCP server" footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.name} loading={save.isPending} onClick={() => save.mutate()}>Add</Button></>}>
      <div className="space-y-4">
        <Field label="Name"><Input value={f.name} onChange={e => setF({ ...f, name: e.target.value })} /></Field>
        <Field label="Transport"><Select value={f.transport} onChange={e => setF({ ...f, transport: e.target.value })}><option value="stdio">stdio (local command)</option><option value="http">Streamable HTTP</option></Select></Field>
        {f.transport === 'stdio' ? <>
          <Field label="Command"><Input value={f.command} onChange={e => setF({ ...f, command: e.target.value })} placeholder="e.g. npx" /></Field>
          <Field label="Arguments" hint="Space separated."><Input value={f.args} onChange={e => setF({ ...f, args: e.target.value })} placeholder="-y @modelcontextprotocol/server-filesystem /path" /></Field>
        </> : <Field label="URL"><Input value={f.url} onChange={e => setF({ ...f, url: e.target.value })} placeholder="https://…/mcp" /></Field>}
        <Field label="Environment" hint="KEY=value per line. Stored encrypted."><Textarea rows={3} value={f.env} onChange={e => setF({ ...f, env: e.target.value })} /></Field>
      </div>
    </Dialog>
  )
}

function ToolRegistry() {
  const q = useQuery({ queryKey: ['tools'], queryFn: () => api.get('/tools') })
  const qc = useQueryClient()
  const patch = useMutation({ mutationFn: ({ id, body }: any) => api.patch(`/tools/${id}`, body), onSuccess: () => qc.invalidateQueries({ queryKey: ['tools'] }) })
  if (q.isLoading) return <Loading />
  if (q.isError) return <ErrorState error={q.error} />
  return (
    <Card pad={false}><table className="w-full text-[13px]">
      <thead><tr className="border-b border-line text-left text-[12px] text-muted"><th className="px-5 py-2.5 font-medium">Tool</th><th className="hidden px-3 font-medium md:table-cell">Permission</th><th className="px-3 font-medium">Source</th><th className="px-3 font-medium">Requires approval</th><th className="px-5 font-medium">Enabled</th></tr></thead>
      <tbody className="divide-y divide-line">{q.data.map((t: any) => (
        <tr key={t.id}>
          <td className="max-w-0 px-5 py-3"><code className="text-[12.5px] text-ink">{t.name}</code><div className="truncate text-[12px] text-muted">{t.description}</div></td>
          <td className="hidden px-3 md:table-cell">{t.permission ? <Badge>{t.permission}</Badge> : <span className="text-muted">none</span>}</td>
          <td className="px-3"><Badge tone={t.provider === 'builtin' ? 'neutral' : 'blue'}>{t.provider === 'builtin' ? 'built-in' : 'MCP'}</Badge></td>
          <td className="px-3"><Toggle checked={t.consequential} onChange={v => patch.mutate({ id: t.id, body: { consequential: v } })} label="" /></td>
          <td className="px-5"><Toggle checked={t.enabled} onChange={v => patch.mutate({ id: t.id, body: { enabled: v } })} label="" /></td>
        </tr>))}</tbody>
    </table></Card>
  )
}
