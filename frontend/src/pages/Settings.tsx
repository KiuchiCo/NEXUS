import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Copy, KeyRound, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { api, auth } from '../lib/api'
import { ago, datetime } from '../lib/format'
import { Badge, Button, Card, Confirm, cx, Dialog, ErrorState, Field, Input, Loading, PageHeader, SectionTitle, Select, StatusBadge,
  Toggle, useToast } from '../components/ui'

const TABS = [['general', 'General'], ['providers', 'AI providers & models'], ['memory', 'Memory & retrieval'], ['agents', 'Agents'],
  ['graphify', 'Codebase map (developer)'], ['security', 'Security & access'], ['notifications', 'Notifications'], ['data', 'Data'], ['system', 'System health']] as const
type Tab = typeof TABS[number][0]

export default function Settings() {
  const [params, setParams] = useSearchParams()
  const tab = (params.get('tab') as Tab) || 'general'
  const s = useQuery({ queryKey: ['settings'], queryFn: () => api.get('/settings') })
  return (
    <>
      <PageHeader eyebrow="Configuration" title="Settings" description="How NEXUS remembers, retrieves, routes models, protects data and notifies you." />
      <div className="grid gap-8 lg:grid-cols-[220px_1fr]">
        <nav className="flex gap-1 overflow-x-auto lg:flex-col">
          {TABS.map(([id, label]) => (
            <button key={id} onClick={() => setParams({ tab: id })}
              className={cx('whitespace-nowrap rounded-lg px-3 py-2 text-left text-[13.5px] transition-colors', tab === id ? 'bg-accent-soft font-medium text-ink shadow-[inset_0_0_0_1px_rgba(167,139,250,0.3)]' : 'text-ink-2 hover:bg-white/[0.04]')}>{label}</button>
          ))}
        </nav>
        <div className="min-w-0 space-y-6">
          {s.isLoading ? <Loading /> : s.isError ? <ErrorState error={s.error} /> : <>
            {tab === 'general' && <Group k="general" s={s.data} title="Workspace" fields={[['workspace_name', 'Workspace name', 'text'], ['owner_name', 'Your name (used in greetings)', 'text']]} />}
            {tab === 'providers' && <><Providers /><Routing s={s.data} /><FishAudioVoice /></>}
            {tab === 'memory' && <><Group k="memory" s={s.data} title="Memory" fields={[
              ['auto_extract', 'Automatically extract memories from completed agent runs', 'bool', 'Extracted facts are deduplicated and, by default, queued for your review.'],
              ['agent_writes_require_approval', 'Agent-written memories need my approval', 'bool'], ['auto_episodic', 'Keep a history of agent jobs and completed tasks', 'bool', 'Shown under Memory → “Automatic activity history”.'],
              ['duplicate_threshold', 'Duplicate similarity threshold', 'number', 'Writes above this cosine similarity reinforce the existing memory instead.'],
              ['related_threshold', 'Related-memory threshold', 'number'], ['stale_days', 'Flag low-importance memories as outdated after (days)', 'number']]} />
              <Group k="retrieval" s={s.data} title="Retrieval" fields={[['limit', 'Results per retrieval', 'number'], ['min_similarity', 'Minimum semantic similarity', 'number'],
                ['similarity_window', 'Keep vector matches within this distance of the best match', 'number'], ['graph_depth', 'Graph hops added to agent context', 'number'],
                ['max_context_chars', 'Max context characters per agent run', 'number']]} />
              <Embeddings /></>}
            {tab === 'agents' && <Group k="agents" s={s.data} title="Execution limits" fields={[['max_delegation_depth', 'Max delegation depth', 'number', 'Agents cannot spawn agents beyond this depth.'],
              ['max_delegations_per_run', 'Max delegations per run', 'number'], ['max_tool_calls_per_run', 'Max tool calls per run', 'number']]} />}
            {tab === 'graphify' && <GraphifyPanel />}
            {tab === 'security' && <><Group k="privacy" s={s.data} title="Privacy" fields={[['send_sensitive_to_external', 'Allow sensitive memories to reach external AI providers', 'bool', 'Off: sensitive memories are only used with local providers such as Ollama.']]} />
              <Tokens /><Password /><SignOutEverywhere /></>}
            {tab === 'notifications' && <Group k="notifications" s={s.data} title="Notify me when" fields={[['on_approval', 'An action or task needs approval', 'bool'], ['on_memory_review', 'Memories need review or conflict', 'bool'],
              ['on_failure', 'An agent run fails', 'bool'], ['on_agent_complete', 'An agent run completes', 'bool'], ['on_deadline', 'A task is due within 24 hours or overdue', 'bool'],
              ['on_workflow', 'A workflow needs approval or fails', 'bool'], ['on_integration_error', 'An integration fails', 'bool']]} />}
            {tab === 'notifications' && <PushDevices />}
            {tab === 'data' && <DataPanel />}
            {tab === 'system' && <SystemPanel />}
          </>}
        </div>
      </div>
    </>
  )
}

function FishAudioVoice() {
  const q = useQuery({ queryKey: ['voice-config'], queryFn: () => api.get('/voice/config') })
  const qc = useQueryClient()
  const toast = useToast()
  const [key, setKey] = useState('')
  const [enabled, setEnabled] = useState(false)
  const [autoSpeak, setAutoSpeak] = useState(false)
  useEffect(() => { if (q.data) { setEnabled(q.data.enabled); setAutoSpeak(q.data.auto_speak) } }, [q.data])
  const save = useMutation({
    mutationFn: () => api.put('/voice/config', { enabled, auto_speak: autoSpeak, api_key: key || null }),
    onSuccess: result => { setKey(''); qc.setQueryData(['voice-config'], result); toast('Fish Audio settings saved') },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  if (q.isLoading) return <Card><Loading /></Card>
  if (q.isError) return <Card><ErrorState error={q.error} /></Card>
  return <Card>
    <SectionTitle>Fish Audio speech</SectionTitle>
    <p className="mb-4 text-[12.5px] text-muted">When enabled, reply text is sent to Fish Audio to generate speech. The API key is encrypted at rest and never returned to the browser. Audio is played in this session and is not saved.</p>
    <div className="space-y-4">
      <Field label="Fish Audio API key" hint={q.data.has_key ? 'A key is saved. Leave blank to keep it.' : 'Stored encrypted on this server.'}>
        <Input type="password" autoComplete="new-password" value={key} onChange={e => setKey(e.target.value)} className="max-w-md" placeholder={q.data.has_key ? 'Saved' : 'Paste API key'} />
      </Field>
      <Toggle checked={enabled} onChange={setEnabled} label="Enable Fish Audio text-to-speech" hint="Enabling sends selected assistant replies to Fish Audio for synthesis." />
      <Toggle checked={autoSpeak} onChange={setAutoSpeak} label="Automatically speak new replies" hint="You can also play any reply with its Read aloud button." />
      <p className="text-[12px] text-muted">Assigned voices: J.A.R.V.I.S. and V.I.S.I.O.N. share one model; E.D.I.T.H., F.R.I.D.A.Y., K.A.R.E.N. and U.L.T.R.O.N. have their own. S.E.N.T.R.Y. and D.U.M-E. have no voice assigned yet.</p>
      <Button size="sm" variant="primary" loading={save.isPending} onClick={() => save.mutate()}>Save voice settings</Button>
    </div>
  </Card>
}

function Group({ k, s, title, fields }: { k: string; s: any; title: string; fields: [string, string, 'text' | 'number' | 'bool', string?][] }) {
  const [v, setV] = useState<any>(s[k])
  useEffect(() => setV(s[k]), [s, k])
  const qc = useQueryClient()
  const toast = useToast()
  const save = useMutation({ mutationFn: (body: any) => api.put(`/settings/${k}`, body), onSuccess: () => { toast('Settings saved'); qc.invalidateQueries({ queryKey: ['settings'] }) }, onError: (e: Error) => toast(e.message, 'error') })
  const dirty = JSON.stringify(v) !== JSON.stringify(s[k])
  const invalid = fields.some(([f, , type]) => type === 'number' && (v[f] === '' || !Number.isFinite(v[f])))
  return (
    <Card>
      <SectionTitle action={dirty && <Button size="sm" variant="primary" disabled={invalid} loading={save.isPending} onClick={() => save.mutate(v)}>Save</Button>}>{title}</SectionTitle>
      <div className="space-y-4">
        {fields.map(([f, label, type, hint]) => type === 'bool'
          ? <Toggle key={f} checked={!!v[f]} onChange={x => { const nv = { ...v, [f]: x }; setV(nv); save.mutate(nv) }} label={label} hint={hint} />
          : <Field key={f} label={label} hint={hint} error={v[f] === '' ? 'Enter a number.' : undefined}><Input aria-invalid={v[f] === ''} type={type} step="any" value={v[f] ?? ''} className="max-w-md" onChange={e => setV({ ...v, [f]: type === 'number' ? (e.target.value === '' ? '' : +e.target.value) : e.target.value })} /></Field>)}
      </div>
    </Card>
  )
}

function Providers() {
  const q = useQuery({ queryKey: ['providers'], queryFn: () => api.get('/providers') })
  const kinds = useQuery({ queryKey: ['providers', 'kinds'], queryFn: () => api.get('/providers/kinds') })
  const qc = useQueryClient()
  const toast = useToast()
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<any>(null)
  const [removing, setRemoving] = useState<any>(null)
  const refresh = () => qc.invalidateQueries({ queryKey: ['providers'] })
  const test = useMutation({ mutationFn: (id: number) => api.post(`/providers/${id}/test`), onSuccess: p => { refresh(); toast(p.status === 'connected' ? `Connected · ${p.models.length} models` : p.last_error, p.status === 'connected' ? 'ok' : 'error') } })
  const chat = useMutation({ mutationFn: (id: number) => api.post(`/providers/${id}/chat-test`, {}), onSuccess: r => toast(`Model replied: “${r.reply.slice(0, 80)}”`), onError: (e: Error) => toast(e.message, 'error') })
  const patch = useMutation({ mutationFn: ({ id, body }: any) => api.patch(`/providers/${id}`, body), onSuccess: refresh })
  const del = useMutation({ mutationFn: (id: number) => api.del(`/providers/${id}`), onSuccess: () => { refresh(); setRemoving(null) } })
  return (
    <Card>
      <SectionTitle action={<Button size="sm" variant="primary" icon={<Plus className="size-3.5" />} onClick={() => setAdding(true)}>Add provider</Button>}>AI providers</SectionTitle>
      <p className="-mt-1 mb-4 text-[12.5px] text-muted">API keys are encrypted at rest and never sent to the browser. Local providers (Ollama, LM Studio) keep all data on this machine.</p>
      {q.isLoading ? <Loading /> : !q.data.length ? <p className="text-[13px] text-muted">No providers yet. Add Anthropic, OpenAI, Google or a local Ollama server.</p> : (
        <ul className="divide-y divide-line">
          {q.data.map((p: any) => (
            <li key={p.id} className="flex flex-wrap items-center gap-3 py-3">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 font-medium">{p.name}<StatusBadge status={p.status} />{p.is_default && <Badge tone="violet">default</Badge>}{p.is_local && <Badge tone="green">local</Badge>}</div>
                <div className="text-[12.5px] text-muted">{p.kind} · {p.default_model ?? 'no default model'} · {p.effective_base_url}{p.has_key ? ` · key ${p.api_key}` : ''}</div>
                {p.last_error && <div className="text-[12.5px] text-bad">{p.last_error}</div>}
              </div>
              {!p.is_default && <Button size="sm" variant="ghost" onClick={() => patch.mutate({ id: p.id, body: { is_default: true } })}>Make default</Button>}
              <Button size="sm" loading={test.isPending && test.variables === p.id} onClick={() => test.mutate(p.id)}>Test connection</Button>
              <Button size="sm" loading={chat.isPending && chat.variables === p.id} onClick={() => chat.mutate(p.id)}>Test model</Button>
              <Button size="sm" variant="ghost" onClick={() => setEditing(p)}>Edit</Button>
              <Button size="sm" variant="ghost" icon={<Trash2 className="size-3.5" />} onClick={() => setRemoving(p)} aria-label="Remove provider" />
            </li>
          ))}
        </ul>
      )}
      {(adding || editing) && <ProviderDialog kinds={kinds.data ?? {}} provider={editing} onClose={() => { setAdding(false); setEditing(null); refresh() }} />}
      <Confirm open={!!removing} onClose={() => setRemoving(null)} onConfirm={() => del.mutate(removing.id)} title={`Remove ${removing?.name}?`} confirmLabel="Remove">Agents using it fall back to the default provider. Its stored key is deleted.</Confirm>
    </Card>
  )
}

function ProviderDialog({ kinds, provider, onClose }: { kinds: any; provider?: any; onClose: () => void }) {
  const isNew = !provider
  const [f, setF] = useState<any>(provider ? { ...provider, api_key: '' } : { name: '', kind: 'anthropic', base_url: '', api_key: '', default_model: 'claude-opus-5-5', is_default: false })
  const toast = useToast()
  const k = kinds[f.kind] ?? {}
  const save = useMutation({
    mutationFn: () => {
      const body: any = { name: f.name, base_url: f.base_url || null, default_model: f.default_model || null }
      if (f.api_key) body.api_key = f.api_key
      return isNew ? api.post('/providers', { ...body, kind: f.kind, is_default: f.is_default }) : api.patch(`/providers/${provider.id}`, body)
    },
    onSuccess: p => { toast(isNew ? (p.status === 'connected' ? 'Provider connected' : `Saved, but the check failed: ${p.last_error}`) : 'Saved', isNew && p.status !== 'connected' ? 'error' : 'ok'); onClose() },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <Dialog open onClose={onClose} title={isNew ? 'Add AI provider' : `Edit ${provider.name}`}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" disabled={!f.name} loading={save.isPending} onClick={() => save.mutate()}>{isNew ? 'Add & test' : 'Save'}</Button></>}>
      <div className="space-y-4">
        {isNew && <Field label="Type"><Select value={f.kind} onChange={e => setF({ ...f, kind: e.target.value, default_model: kinds[e.target.value]?.suggested?.[0] ?? '' })}>
          {Object.keys(kinds).map(x => <option key={x} value={x}>{x.replace('_', '-')}</option>)}</Select></Field>}
        <Field label="Name"><Input value={f.name} onChange={e => setF({ ...f, name: e.target.value })} placeholder="e.g. Anthropic" /></Field>
        <Field label="Base URL" hint={k.base_url ? `Default: ${k.base_url}` : 'Required for OpenAI-compatible servers, e.g. http://localhost:1234/v1'}><Input value={f.base_url ?? ''} onChange={e => setF({ ...f, base_url: e.target.value })} /></Field>
        {(k.needs_key || f.kind === 'openai_compatible' || !isNew) && <Field label="API key" hint={!isNew && provider.has_key ? `Stored (${provider.api_key}). Leave empty to keep it.` : 'Encrypted at rest.'}><Input type="password" autoComplete="off" value={f.api_key} onChange={e => setF({ ...f, api_key: e.target.value })} /></Field>}
        <Field label="Default model"><Input list="prov-models" value={f.default_model ?? ''} onChange={e => setF({ ...f, default_model: e.target.value })} />
          <datalist id="prov-models">{[...(k.suggested ?? []), ...(provider?.models ?? [])].map((m: string) => <option key={m} value={m} />)}</datalist></Field>
        {isNew && <Toggle checked={f.is_default} onChange={v => setF({ ...f, is_default: v })} label="Use as default provider" />}
      </div>
    </Dialog>
  )
}

function Routing({ s }: { s: any }) {
  const providers = useQuery({ queryKey: ['providers'], queryFn: () => api.get('/providers') })
  const [v, setV] = useState<any>(s.routing)
  const [pricesText, setPricesText] = useState(JSON.stringify(s.routing.model_prices ?? {}, null, 2))
  const qc = useQueryClient()
  const toast = useToast()
  const save = useMutation({ mutationFn: () => api.put('/settings/routing', v), onSuccess: () => { toast('Routing saved'); qc.invalidateQueries({ queryKey: ['settings'] }) } })
  const def = providers.data?.find((p: any) => String(p.id) === String(v.default_provider_id)) ?? providers.data?.find((p: any) => p.is_default)
  return (
    <Card>
      <SectionTitle action={<Button size="sm" variant="primary" loading={save.isPending} onClick={() => save.mutate()}>Save</Button>}>Model routing</SectionTitle>
      <p className="-mt-1 mb-4 text-[12.5px] text-muted">Requests are classified as easy, standard or hard with a visible reason and heuristic confidence. Low-confidence requests stay on the standard lane. An agent-specific model still takes precedence; empty standard and hard lanes use the provider default.</p>
      <div className="grid gap-4 md:grid-cols-2">
        <Field label="Routing provider"><Select value={v.default_provider_id ?? ''} onChange={e => setV({ ...v, default_provider_id: e.target.value ? +e.target.value : null })}><option value="">Default provider</option>{providers.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
        <Field label="Hard threshold (characters)" hint="Long requests are routed to the hard lane; 0 disables this signal"><Input type="number" min="0" value={v.complex_threshold_chars} onChange={e => setV({ ...v, complex_threshold_chars: +e.target.value })} /></Field>
        <Field label="Easy model" hint="Empty uses legacy fast model, then provider default"><Input list="route-models" value={v.easy_model ?? ''} onChange={e => setV({ ...v, easy_model: e.target.value || null })} /></Field>
        <Field label="Standard model" hint="Empty = provider default"><Input list="route-models" value={v.standard_model ?? ''} onChange={e => setV({ ...v, standard_model: e.target.value || null })} /></Field>
        <Field label="Hard model" hint="Empty = provider default"><Input list="route-models" value={v.complex_model ?? ''} onChange={e => setV({ ...v, complex_model: e.target.value || null })} /></Field>
        <Field label="Legacy fast fallback" hint="Kept for existing easy-lane settings"><Input list="route-models" value={v.fast_model ?? ''} onChange={e => setV({ ...v, fast_model: e.target.value || null })} /></Field>
        <Field label="Maximum output tokens per model call" hint="Also bounds worst-case budget estimates"><Input type="number" min="1" max="200000" value={v.max_output_tokens ?? 4096} onChange={e => setV({ ...v, max_output_tokens: +e.target.value })} /></Field>
        <Field label="Per-run budget (USD)" hint="Leave blank to disable"><Input type="number" min="0" step="0.01" value={v.per_run_budget_usd ?? ''} onChange={e => setV({ ...v, per_run_budget_usd: e.target.value === '' ? null : +e.target.value })} /></Field>
        <Field label="Per-task budget (USD)" hint="Leave blank to disable"><Input type="number" min="0" step="0.01" value={v.per_task_budget_usd ?? ''} onChange={e => setV({ ...v, per_task_budget_usd: e.target.value === '' ? null : +e.target.value })} /></Field>
        <Field label="Per-agent daily budget (USD)" hint="Leave blank to disable"><Input type="number" min="0" step="0.01" value={v.per_agent_daily_budget_usd ?? ''} onChange={e => setV({ ...v, per_agent_daily_budget_usd: e.target.value === '' ? null : +e.target.value })} /></Field>
        <Field label="Global daily budget (USD)" hint="Leave blank to disable"><Input type="number" min="0" step="0.01" value={v.global_daily_budget_usd ?? ''} onChange={e => setV({ ...v, global_daily_budget_usd: e.target.value === '' ? null : +e.target.value })} /></Field>
        <Field label="Global monthly budget (USD)" hint="Leave blank to disable"><Input type="number" min="0" step="0.01" value={v.global_monthly_budget_usd ?? ''} onChange={e => setV({ ...v, global_monthly_budget_usd: e.target.value === '' ? null : +e.target.value })} /></Field>
        <Field label="Model prices (JSON)" hint={'Per million tokens, keyed as "providerId:model" with input_usd_per_million and output_usd_per_million'}><textarea className="min-h-24 w-full rounded border border-line bg-panel px-3 py-2 font-mono text-xs text-ink" value={pricesText} onChange={e => { setPricesText(e.target.value); try { setV({ ...v, model_prices: JSON.parse(e.target.value) }) } catch { /* keep the prior valid value until JSON is complete */ } }} /></Field>
        <datalist id="route-models">{(def?.models ?? []).map((m: string) => <option key={m} value={m} />)}</datalist>
      </div>
    </Card>
  )
}

function Embeddings() {
  const st = useQuery({ queryKey: ['dashboard', 'status'], queryFn: () => api.get('/system/status') })
  const qc = useQueryClient()
  const toast = useToast()
  const reindex = useMutation({ mutationFn: () => api.post('/search/reindex'), onSuccess: r => { toast(`Reindexed ${r.reindexed} records`); qc.invalidateQueries() }, onError: (e: Error) => toast(e.message, 'error') })
  const e = st.data?.embeddings
  return (
    <Card>
      <SectionTitle action={<Button size="sm" icon={<RefreshCw className="size-3.5" />} loading={reindex.isPending} onClick={() => reindex.mutate()}>Rebuild index</Button>}>Embeddings</SectionTitle>
      {e && <div className="text-[13px] text-ink-2">Backend <b>{e.backend}</b> · model <code>{e.model}</code> · {e.dim} dimensions · {e.ok === false ? <span className="text-bad">unavailable: {e.error}</span> : e.ok ? <span className="text-ok">healthy</span> : 'not used yet'}</div>}
      <p className="mt-2 text-[12.5px] text-muted">Embeddings are always computed locally (NEXUS_EMBEDDING_BACKEND in .env), so indexing never sends your data to a cloud provider. Rebuild after changing the backend or model.</p>
    </Card>
  )
}

function GraphifyPanel() {
  const st = useQuery({ queryKey: ['graphify'], queryFn: () => api.get('/system/graphify') })
  const qc = useQueryClient()
  const toast = useToast()
  const update = useMutation({ mutationFn: () => api.post('/system/graphify/update'), onSuccess: r => { toast(`Graph updated: ${r.before.nodes} → ${r.after.nodes} entities`); qc.invalidateQueries() }, onError: (e: Error) => toast(e.message, 'error') })
  const g = st.data
  return (
    <>
      <Card>
        <SectionTitle action={<Button size="sm" variant="primary" loading={update.isPending} onClick={() => update.mutate()}>Update now</Button>}>Graphify codebase graph</SectionTitle>
        {!g ? <Loading /> : <div className="space-y-3 text-[13px]">
          <div className="flex flex-wrap gap-2"><Badge tone={g.available ? 'green' : 'red'}>CLI {g.available ? 'installed' : 'missing'}</Badge><Badge tone={g.stale ? 'amber' : 'green'}>{g.stale ? `${g.changed_count} changed files` : 'up to date'}</Badge>
            <Badge tone={g.git_hooks ? 'green' : 'amber'}>git hooks {g.git_hooks ? 'installed' : 'missing'}</Badge></div>
          <div className="text-ink-2">{g.nodes.toLocaleString()} entities · {g.edges.toLocaleString()} relationships · <code>{g.path}</code> · updated {g.updated_at ? ago(g.updated_at) : 'never'}</div>
          {g.changed_files.length > 0 && <div><div className="mb-1 text-muted">Changed since the last build:</div><ul className="max-h-40 overflow-y-auto rounded-md bg-sunken p-3 font-mono text-[11.5px]">{g.changed_files.map((f: string) => <li key={f}>{f}</li>)}</ul></div>}
          <p className="text-[12.5px] text-muted">Graphify maps the NEXUS source code (files, classes, functions, docs) for development sessions and the Coding Agent. Git hooks rebuild it after each commit, checkout and merge; “Update now” runs <code>graphify update .</code> (local AST parsing, no LLM). Workflows can also run the <code>update_graphify</code> action. This graph is separate from your runtime knowledge graph.</p>
        </div>}
      </Card>
    </>
  )
}

function Tokens() {
  const q = useQuery({ queryKey: ['tokens'], queryFn: () => api.get('/tokens') })
  const scopes = useQuery({ queryKey: ['tokens', 'scopes'], queryFn: () => api.get('/tokens/scopes') })
  const qc = useQueryClient()
  const toast = useToast()
  const [creating, setCreating] = useState(false)
  const [name, setName] = useState('')
  const [sel, setSel] = useState<string[]>(['memory:read', 'graph:read', 'projects:read', 'decisions:read', 'tasks:read', 'documents:read'])
  const [created, setCreated] = useState<string | null>(null)
  const [cmd, setCmd] = useState('')
  const create = useMutation({ mutationFn: () => api.post('/tokens', { name, scopes: sel }), onSuccess: t => { setCreated(t.token); setCmd(t.connect_command); setCreating(false); setName(''); qc.invalidateQueries({ queryKey: ['tokens'] }) }, onError: (e: Error) => toast(e.message, 'error') })
  const revoke = useMutation({ mutationFn: (id: number) => api.del(`/tokens/${id}`), onSuccess: () => qc.invalidateQueries({ queryKey: ['tokens'] }) })
  return (
    <Card>
      <SectionTitle action={<Button size="sm" variant="primary" icon={<KeyRound className="size-3.5" />} onClick={() => setCreating(true)}>New token</Button>}>Access tokens for external agents (MCP)</SectionTitle>
      <p className="-mt-1 mb-4 text-[12.5px] text-muted">Let tools such as Claude Code search and contribute to NEXUS through its MCP server. Each token has explicit scopes; only a hash is stored and writes are attributed and reviewed.</p>
      {created && <div className="mb-4 rounded-lg border border-ok/30 bg-ok-soft p-3 text-[13px]">
        <div className="mb-1 font-medium text-ok">Copy this token now. It will not be shown again.</div>
        <div className="flex items-center gap-2"><code className="flex-1 break-all rounded bg-sunken px-2 py-1 text-[12px]">{created}</code><Button size="sm" icon={<Copy className="size-3.5" />} onClick={() => { navigator.clipboard.writeText(created); toast('Copied') }}>Copy</Button></div>
        <div className="mt-2 flex items-center justify-between text-muted">Connect from Claude Code:<Button size="sm" variant="ghost" icon={<Copy className="size-3.5" />} onClick={() => { navigator.clipboard.writeText(cmd); toast('Copied') }}>Copy command</Button></div><code className="block break-all rounded bg-sunken px-2 py-1 text-[11.5px]">{cmd}</code>
      </div>}
      {!q.data?.length ? <p className="text-[13px] text-muted">No tokens yet.</p> : <ul className="divide-y divide-line">{q.data.map((t: any) => (
        <li key={t.id} className="flex flex-wrap items-center gap-3 py-2.5 text-[13px]">
          <span className="min-w-0 flex-1"><span className="font-medium">{t.name}</span> <code className="text-muted">{t.prefix}…</code>
            <span className="block text-[12px] text-muted">{t.scopes.join(', ')} · created {ago(t.created_at)} · {t.last_used_at ? `last used ${ago(t.last_used_at)}` : 'never used'}</span></span>
          {t.revoked ? <Badge tone="red">revoked</Badge> : <Button size="sm" variant="danger" onClick={() => revoke.mutate(t.id)}>Revoke</Button>}
        </li>))}</ul>}
      {creating && <Dialog open onClose={() => setCreating(false)} title="New access token" footer={<><Button variant="ghost" onClick={() => setCreating(false)}>Cancel</Button><Button variant="primary" disabled={!name || !sel.length} loading={create.isPending} onClick={() => create.mutate()}>Create token</Button></>}>
        <div className="space-y-4"><Field label="Name"><Input value={name} onChange={e => setName(e.target.value)} placeholder="e.g. Claude Code laptop" /></Field>
          <div className="space-y-1.5">{Object.entries(scopes.data ?? {}).map(([k, label]: any) => (
            <label key={k} className="flex items-center gap-2.5 text-[13px]"><input type="checkbox" className="accent-[#8b5cf6]" checked={sel.includes(k)} onChange={() => setSel(x => x.includes(k) ? x.filter(y => y !== k) : [...x, k])} />
              <code className="w-32 text-[12px] text-accent-ink">{k}</code>{label}</label>))}</div></div>
      </Dialog>}
    </Card>
  )
}

function Password() {
  const [f, setF] = useState({ current: '', new: '' })
  const toast = useToast()
  const save = useMutation({ mutationFn: () => api.post('/auth/password', f), onSuccess: r => { auth.set(r.token); toast('Password changed. Other sessions are signed out.'); setF({ current: '', new: '' }) }, onError: (e: Error) => toast(e.message, 'error') })
  return (
    <Card>
      <SectionTitle>Password</SectionTitle>
      <form className="grid max-w-md gap-4" onSubmit={e => { e.preventDefault(); save.mutate() }}>
        <Field label="Current password"><Input type="password" autoComplete="current-password" value={f.current} onChange={e => setF({ ...f, current: e.target.value })} /></Field>
        <Field label="New password" hint="At least 8 characters."><Input type="password" autoComplete="new-password" minLength={8} value={f.new} onChange={e => setF({ ...f, new: e.target.value })} /></Field>
        <Button type="submit" className="justify-self-start" disabled={!f.current || f.new.length < 8} loading={save.isPending}>Change password</Button>
      </form>
    </Card>
  )
}

function SignOutEverywhere() {
  const toast = useToast()
  const [confirm, setConfirm] = useState(false)
  const go = useMutation({ mutationFn: () => api.post('/auth/sign-out-everywhere'),
    onSuccess: r => { auth.set(r.token); setConfirm(false); toast('Signed out of every other device') }, onError: (e: Error) => toast(e.message, 'error') })
  return (
    <Card><SectionTitle>Devices</SectionTitle>
      <p className="mb-3 text-[13px] text-muted">Lost your phone, or signed in somewhere you shouldn't have? This ends every session except this one. Sign-ins and their device are listed under Activity → security.</p>
      <Button variant="danger" onClick={() => setConfirm(true)}>Sign out of every other device</Button>
      <Confirm open={confirm} onClose={() => setConfirm(false)} onConfirm={() => go.mutate()} loading={go.isPending} confirmLabel="Sign out everywhere"
        title="Sign out of every other device?">Your phone, other browsers and installed apps will need to sign in again.</Confirm>
    </Card>
  )
}

const b64 = (s: string) => { const p = '='.repeat((4 - s.length % 4) % 4); return Uint8Array.from(atob((s + p).replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0)) }

/** Web Push on this device. On iPhone it works once NEXUS is added to the Home Screen (iOS 16.4+). */
function PushDevices() {
  const toast = useToast()
  const qc = useQueryClient()
  const devices = useQuery({ queryKey: ['push-devices'], queryFn: () => api.get('/push/devices') })
  const supported = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window
  const ios = /iPhone|iPad/.test(navigator.userAgent), standalone = matchMedia('(display-mode: standalone)').matches
  const [sub, setSub] = useState<PushSubscription | null>(null)
  useEffect(() => { if (supported) navigator.serviceWorker.ready.then(r => r.pushManager.getSubscription()).then(setSub).catch(() => {}) }, [supported])
  const refresh = () => qc.invalidateQueries({ queryKey: ['push-devices'] })
  const enable = useMutation({
    mutationFn: async () => {
      if (await Notification.requestPermission() !== 'granted') throw new Error('Notifications were not allowed. Turn them on for NEXUS in the device settings.')
      const { public_key } = await api.get('/push/key')
      const reg = await navigator.serviceWorker.ready
      const s = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64(public_key) })
      await api.post('/push/subscribe', s.toJSON())
      setSub(s)
    },
    onSuccess: () => { toast('Notifications are on for this device'); refresh() }, onError: (e: Error) => toast(e.message, 'error'),
  })
  const disable = useMutation({
    mutationFn: async () => { if (sub) { await api.post('/push/unsubscribe', { endpoint: sub.endpoint }); await sub.unsubscribe() } setSub(null) },
    onSuccess: () => { toast('Notifications are off for this device'); refresh() },
  })
  const test = useMutation({ mutationFn: () => api.post('/push/test'), onSuccess: r => toast(`Sent to ${r.sent} device(s)`), onError: (e: Error) => toast(e.message, 'error') })
  const remove = useMutation({ mutationFn: (id: number) => api.post('/push/unsubscribe', { id }), onSuccess: refresh })
  return (
    <Card><SectionTitle>Notifications on your devices</SectionTitle>
      <p className="mb-3 text-[13px] text-muted">The choices above decide what is sent; this sends them to your phone or computer even when NEXUS is closed. Messages are encrypted to the device and kept short.</p>
      {!supported ? <p className="text-[13px] text-amber">{ios && !standalone ? 'On iPhone, first add NEXUS to your Home Screen (Share → Add to Home Screen), open it from there, then come back here.'
        : 'This browser cannot receive push notifications.'}</p>
        : <div className="flex flex-wrap gap-2">
          {sub ? <Button variant="ghost" loading={disable.isPending} onClick={() => disable.mutate()}>Turn off on this device</Button>
            : <Button variant="primary" loading={enable.isPending} onClick={() => enable.mutate()}>Turn on for this device</Button>}
          <Button disabled={!devices.data?.length} loading={test.isPending} onClick={() => test.mutate()}>Send a test</Button>
        </div>}
      {devices.data?.length > 0 && <ul className="mt-4 divide-y divide-line text-[13px]">{devices.data.map((d: any) => (
        <li key={d.id} className="flex items-center gap-3 py-2"><span className="min-w-0 flex-1 truncate">{/iPhone/.test(d.device) ? 'iPhone' : /iPad/.test(d.device) ? 'iPad' : /Mac/.test(d.device) ? 'Mac' : 'Device'} · <span className="text-muted">{d.device}</span></span>
          <span className="text-[12px] text-muted">{d.last_ok_at ? `last delivered ${ago(d.last_ok_at)}` : 'not used yet'}</span>
          <Button size="sm" variant="ghost" onClick={() => remove.mutate(d.id)}>Remove</Button></li>))}</ul>}
    </Card>
  )
}

function DataPanel() {
  const toast = useToast()
  const qc = useQueryClient()
  const [confirm, setConfirm] = useState(false)
  const purge = useMutation({ mutationFn: () => api.post('/ai/purge-transient'), onSuccess: r => { toast(`Purged ${r.purged} transient sessions`); setConfirm(false); qc.invalidateQueries() } })
  const exportData = async () => {
    const r = await fetch('/api/system/export', { headers: { Authorization: `Bearer ${auth.token}` } })
    const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = `nexus-export-${new Date().toISOString().slice(0, 10)}.json`; a.click()
    toast('Export downloaded')
  }
  return (
    <>
      <Card><SectionTitle>Export</SectionTitle><p className="mb-3 text-[13px] text-muted">Download projects, memories, tasks, decisions, documents (text), agents and workflows as JSON. Credentials are never exported.</p><Button onClick={exportData}>Download export</Button></Card>
      <Card><SectionTitle>Transient sessions</SectionTitle><p className="mb-3 text-[13px] text-muted">Delete every Intelligence session marked as not retained. Durable memories are unaffected.</p><Button variant="danger" onClick={() => setConfirm(true)}>Purge transient sessions</Button></Card>
      <Confirm open={confirm} onClose={() => setConfirm(false)} onConfirm={() => purge.mutate()} loading={purge.isPending} title="Purge transient sessions?" confirmLabel="Purge">Sessions with “Retain” switched off are permanently deleted.</Confirm>
    </>
  )
}

function SystemPanel() {
  const q = useQuery({ queryKey: ['diagnostics'], queryFn: () => api.get('/system/diagnostics') })
  const status = useQuery({ queryKey: ['system-status'], queryFn: () => api.get('/system/status') })
  const qc = useQueryClient()
  const toast = useToast()
  const [confirmStop, setConfirmStop] = useState(false)
  const stop = useMutation({ mutationFn: () => api.post('/system/emergency-stop', {}), onSuccess: (r: any) => {
    toast(`Emergency stop active · ${r.cancelled_runs} run(s) cancelled`, 'error')
    qc.invalidateQueries({ queryKey: ['system-status'] }); qc.invalidateQueries({ queryKey: ['diagnostics'] })
  }, onError: (e: Error) => toast(e.message, 'error') })
  const resume = useMutation({ mutationFn: () => api.post('/system/resume-execution', {}), onSuccess: () => {
    toast('Agent execution resumed'); qc.invalidateQueries({ queryKey: ['system-status'] }); qc.invalidateQueries({ queryKey: ['diagnostics'] })
  }, onError: (e: Error) => toast(e.message, 'error') })
  if (q.isLoading) return <Loading label="Running checks" />
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />
  const { checks, summary } = q.data
  const stopped = !!status.data?.emergency_stop
  const DOT: Record<string, string> = { ok: 'bg-ok', warn: 'bg-amber', error: 'bg-bad' }
  return (
    <>
    <Card className={stopped ? 'border-bad/50' : undefined}>
      <SectionTitle action={stopped
        ? <Button size="sm" loading={resume.isPending} onClick={() => resume.mutate()}>Resume agent execution</Button>
        : <Button size="sm" variant="danger" loading={stop.isPending} onClick={() => setConfirmStop(true)}>Emergency stop</Button>}>
        {stopped ? 'Agent execution stopped' : 'Agent execution controls'}</SectionTitle>
      <p className="text-[13px] text-muted">{stopped
        ? 'New runs are blocked. Queued and active runs were cancelled. Resume when it is safe to continue.'
        : 'Stop blocks new agent runs and cancels queued or active runs. A provider request already in flight may still return, but its result will be discarded.'}</p>
      {status.isError && <p className="mt-2 text-[12px] text-bad">Could not read the current stop state.</p>}
    </Card>
    <Confirm open={confirmStop} onClose={() => setConfirmStop(false)} onConfirm={() => { setConfirmStop(false); stop.mutate() }} loading={stop.isPending} title="Stop all agent execution?" confirmLabel="Emergency stop">
      New agent runs will be blocked and queued or active runs will be cancelled.
    </Confirm>
    <Card>
      <SectionTitle action={<Button size="sm" loading={q.isFetching} onClick={() => q.refetch()}>Run checks again</Button>}>
        System health · {summary.ok} ok{summary.warn ? ` · ${summary.warn} warning` : ''}{summary.error ? ` · ${summary.error} failing` : ''}</SectionTitle>
      <ul className="divide-y divide-line">
        {checks.map((c: any) => (
          <li key={c.key} className="flex flex-wrap items-center gap-3 py-2.5 text-[13.5px]">
            <span className={cx('flex size-4 shrink-0 items-center justify-center rounded-full', DOT[c.status])}>{c.status === 'ok' && <Check className="size-3 text-black" strokeWidth={3} />}</span>
            <span className="w-56">{c.label}</span>
            <span className="min-w-0 flex-1 text-muted">{c.detail}</span>
            {c.action && (c.href ? <Link to={c.href} className="text-[12.5px] text-accent-ink hover:underline">{c.action}</Link> : <span className="text-[12.5px] text-ink-2">{c.action}</span>)}
          </li>))}
      </ul>
      <p className="mt-3 text-[12px] text-muted">Checked {datetime(checks[0]?.checked_at)}. Every status comes from a live check or a stored result with its time. Nothing is assumed healthy.</p>
    </Card>
    </>
  )
}
