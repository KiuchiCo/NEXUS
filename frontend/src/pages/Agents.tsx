import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookmarkPlus, MessageSquarePlus, Pause, Play, Plus, RefreshCw, Square, Trash2, Wrench } from 'lucide-react'
import { api } from '../lib/api'
import { availableAgent, hudAccent, identity, isRosterAgent, isSynth } from '../lib/agentIdentity'
import { DomainLinks, HandoverNotice, Hologram, VoiceStatus } from '../components/Hud'
import { CommandBar } from './Home'
import { ago, datetime, hrefFor, md } from '../lib/format'
import { Badge, Button, Card, Confirm, cx, Dialog, ErrorState, Field, Input, Loading, Meta, PageHeader, SectionTitle, Select,
  StatusBadge, Tabs, Textarea, useToast } from '../components/ui'

export default function Agents() {
  const q = useQuery({ queryKey: ['agents'], queryFn: () => api.get('/agents') })
  const runs = useQuery({ queryKey: ['runs', 'recent'], queryFn: () => api.get('/agents/runs', { top_level: true, limit: 12 }) })
  const queued = useQuery({ queryKey: ['runs', 'queue'], queryFn: () => api.get('/agents/runs', { status: 'queued', limit: 200 }), refetchInterval: 15000 })
  const providers = useQuery({ queryKey: ['providers'], queryFn: () => api.get('/providers') })
  const dash = useQuery({ queryKey: ['dashboard'], queryFn: () => api.get('/system/dashboard') })
  const [search, setSearch] = useState('')
  const [creating, setCreating] = useState(false)
  const [params, setParams] = useSearchParams()
  useEffect(() => { if (params.get('new')) { setCreating(true); setParams({}, { replace: true }) } }, [params, setParams])
  const results = (q.data ?? []).filter((a: any) => !isSynth(a) && `${a.name} ${identity(a.slug).name} ${a.role}`.toLowerCase().includes(search.trim().toLowerCase()))

  function renderCard(a: any) {
    const { Icon } = identity(a.slug)
    const sample = queued.data?.items
    const queue = !queued.isError && sample ? sample.filter((r: any) => r.agent_id === a.id).length : undefined
    const isPartial = !!sample && queued.data.total > sample.length
    const activity = dash.isError ? undefined : dash.data?.agents.find((entry: any) => entry.id === a.id)
    const provider = providers.data?.find((p: any) => p.id === a.provider_id)
    const latest = a.last_run_at ?? runs.data?.items.find((run: any) => run.agent_id === a.id)?.created_at
    return (
      <Link key={a.id} to={`/agents/${a.id}`} className="hud group block h-full rounded-xl" style={hudAccent(a.slug)}>
        <Card className="h-full group-hover:brightness-125">
          <div className="mb-3 flex flex-wrap items-start gap-3">
            <span className="hud-accent flex size-10 shrink-0 items-center justify-center rounded-md border border-current/25"><Icon aria-hidden="true" className="size-5" /></span>
            <div className="min-w-0 flex-1"><h3 className="text-base">{a.name}</h3><p className="text-xs text-ink-2">{a.role}</p></div>
            <StatusBadge status={availableAgent(a) ? 'enabled' : a.lifecycle_state && a.lifecycle_state !== 'active' ? a.lifecycle_state : a.status} />
          </div>
          <p className="mb-3 text-sm text-ink-2">{a.description}</p>
          <Meta items={[
            ['Work', activity?.current ?? (activity ? 'No active request' : 'Unavailable')],
            ['Queue', queue === undefined ? 'Unavailable' : isPartial ? `At least ${queue}` : queue],
            ['Last run', latest ? ago(latest) : '—'],
            ['Model', [provider?.name ?? 'Provider routing', a.model ?? 'Model routing'].join(' · ')],
            ['Run outcomes', `${a.stats.completed} completed · ${a.stats.failed} failed`],
            ['Tokens', a.stats.tokens.toLocaleString()],
          ]} />
        </Card>
      </Link>
    )
  }

  const roster = results.filter(isRosterAgent)
  const additional = results.filter((a: any) => !isRosterAgent(a))
  return (
    <div className="hud" style={hudAccent('orchestrator')}>
      <PageHeader title="Agent Headquarters" actions={<>
        <Link to="/agent-network" className="hud-shortcut">Agent Network</Link>
        <Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>New agent</Button>
      </>} />
      <Input className="mb-4 max-w-sm" value={search} onChange={e => setSearch(e.target.value)} aria-label="Search agents" placeholder="Search names and roles" />
      {q.isLoading ? <Loading /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : (
        <>
          {!roster.length && <p className="text-sm text-muted">{search ? 'No runtime agents match.' : 'No runtime agents registered.'}</p>}
          <div className="grid gap-3 md:grid-cols-2 2xl:grid-cols-3">{roster.map(renderCard)}</div>
          {!!additional.length && <details className="mt-6">
            <summary className="hud-shortcut cursor-pointer">Additional registered agents</summary>
            <div className="mt-3 grid gap-3 md:grid-cols-2 2xl:grid-cols-3">{additional.map(renderCard)}</div>
          </details>}
        </>
      )}
      <SectionTitle className="mt-8">Recent runs</SectionTitle>
      {runs.isError ? <ErrorState error={runs.error} retry={() => runs.refetch()} /> : <RunsTable runs={runs.data?.items} />}
      {creating && <AgentEditor agent={{}} onClose={() => setCreating(false)} />}
    </div>
  )
}

function RunsTable({ runs, onOpen }: { runs?: any[]; onOpen?: (id: number) => void }) {
  if (!runs) return <Loading />
  if (!runs.length) return <p className="text-[13px] text-muted">No runs yet.</p>
  return (
    <Card pad={false}><table className="w-full text-[13px]">
      <thead><tr className="border-b border-line text-left text-[12px] text-muted"><th className="px-5 py-2.5 font-medium">Request</th><th className="hidden px-3 font-medium md:table-cell">Agent</th><th className="hidden px-3 font-medium md:table-cell">Model</th><th className="px-3 font-medium">Status</th><th className="px-5 text-right font-medium">When</th></tr></thead>
      <tbody className="divide-y divide-line">{runs.map(r => (
        <tr key={r.id} className="hover:bg-sunken/40">
          <td className="max-w-0 px-3 py-2.5 sm:px-5">
            {onOpen ? <button className="block max-w-full truncate text-left hover:underline" onClick={() => onOpen(r.id)}>{r.input}</button>
              : <Link className="block truncate hover:underline" to={`/agents/${r.agent_id}?run=${r.id}`}>{r.input}</Link>}
            {r.parent_run_id && <div className="text-[11.5px] text-muted">Delegated from run #{r.parent_run_id}</div>}
          </td>
          <td className="hidden px-3 md:table-cell">{r.agent_name}</td><td className="hidden px-3 text-muted md:table-cell">{r.model ?? '—'}</td>
          <td className="px-3"><StatusBadge status={r.status} /></td><td className="px-5 text-right text-muted">{ago(r.created_at)}</td>
        </tr>))}</tbody>
    </table></Card>
  )
}

export function AgentDetail() {
  const { id } = useParams()
  return <AgentWorkspace key={id} aid={Number(id)} />
}

function AgentWorkspace({ aid }: { aid: number }) {
  const [params, setParams] = useSearchParams()
  const runId = params.get('run')
  const [tab, setTab] = useState<'overview' | 'runs' | 'config'>(runId ? 'runs' : 'overview')
  const [task, setTask] = useState('')
  const [confirm, setConfirm] = useState(false)
  const [confirmRetire, setConfirmRetire] = useState(false)
  const qc = useQueryClient()
  const nav = useNavigate()
  const toast = useToast()
  const q = useQuery({ queryKey: ['agents', aid], queryFn: () => api.get(`/agents/${aid}`) })
  const runs = useQuery({ queryKey: ['runs', 'agent', aid], queryFn: () => api.get('/agents/runs', { agent_id: aid, limit: 50 }) })
  const providers = useQuery({ queryKey: ['providers'], queryFn: () => api.get('/providers') })
  const sessions = useQuery({ queryKey: ['conversations'], queryFn: () => api.get('/ai/conversations') })
  const openConversation = useMutation({
    mutationFn: async () => {
      const agent = await api.get(`/agents/${aid}`)
      if (!availableAgent(agent)) throw new Error(`${agent.name} is unavailable for a new conversation.`)
      return api.post('/ai/conversations', { agent_id: aid, title: `Conversation with ${agent.name}` })
    },
    onSuccess: session => { qc.invalidateQueries({ queryKey: ['conversations'] }); nav(`/intelligence/${session.id}`) },
    onError: (error: Error) => toast(error.message, 'error'),
  })
  const run = useMutation({ mutationFn: () => api.post(`/agents/${aid}/run`, { input: task }), onSuccess: r => { setTask(''); setTab('runs'); setParams({ run: String(r.id) }) }, onError: (e: Error) => toast(e.message, 'error') })
  const patch = useMutation({ mutationFn: (b: any) => api.patch(`/agents/${aid}`, b), onSuccess: () => qc.invalidateQueries({ queryKey: ['agents'] }), onError: (e: Error) => toast(e.message, 'error') })
  const lifecycle = useMutation({ mutationFn: (action: string) => api.post(`/agents/${aid}/lifecycle/${action}`, {}), onSuccess: (r: any, action) => {
    toast(action === 'test' ? 'Isolated smoke test queued' : `Agent ${action === 'activate' ? 'activated' : action === 'retire' ? 'retired' : action + 'd'}`)
    qc.invalidateQueries({ queryKey: ['agents'] }); qc.invalidateQueries({ queryKey: ['runs'] })
    if (action === 'test' && r.id) { setTab('runs'); setParams({ run: String(r.id) }) }
  }, onError: (e: Error) => toast(e.message, 'error') })
  const del = useMutation({ mutationFn: () => api.del(`/agents/${aid}`), onSuccess: () => { toast('Agent deleted'); qc.invalidateQueries({ queryKey: ['agents'] }); nav('/agents') } })
  if (q.isLoading) return <Loading />
  if (q.isError) return <ErrorState error={q.error} />
  const a = q.data
  const isAvailable = availableAgent(a)
  const agentSessions = sessions.data?.filter((session: any) => session.agent_id === aid) ?? []
  const prov = providers.data?.find((p: any) => p.id === a.provider_id)
  const lifecycleAction: Record<string, { action: string; label: string }> = {
    configured: { action: 'validate', label: 'Validate policy' }, validated: { action: 'test', label: 'Run isolated smoke test' },
    tested: { action: 'approve', label: `Approve version ${a.version}` }, approved: { action: 'activate', label: 'Activate in production' },
    suspended: { action: 'activate', label: 'Resume approved version' },
  }
  const nextLifecycle = !a.is_system ? lifecycleAction[a.lifecycle_state] : undefined
  return (
    <div className="hud space-y-4" style={hudAccent(a.slug)}>
      <Link className="hud-shortcut" to="/agents">Agent Headquarters</Link>
      <HandoverNotice />
      <PageHeader eyebrow={a.role} title={a.name} description={a.description}
        actions={<>
          {a.is_system ? <Button icon={a.status === 'active' ? <Pause className="size-4" /> : <Play className="size-4" />} onClick={() => patch.mutate({ status: a.status === 'active' ? 'paused' : 'active' })}>{a.status === 'active' ? 'Pause' : 'Resume'}</Button>
            : a.lifecycle_state === 'active' ? <Button icon={<Pause className="size-4" />} onClick={() => patch.mutate({ status: 'paused' })}>Suspend</Button>
              : nextLifecycle ? <Button variant="primary" loading={lifecycle.isPending} onClick={() => lifecycle.mutate(nextLifecycle.action)}>{nextLifecycle.label}</Button> : null}
          {!a.is_system && a.lifecycle_state !== 'retired' && <Button variant="ghost" onClick={() => setConfirmRetire(true)}>Retire</Button>}
          {!a.is_system && <Button variant="ghost" icon={<Trash2 className="size-4" />} onClick={() => setConfirm(true)}>Delete</Button>}</>} />
      {!a.is_system && <Card><div className="flex flex-wrap items-center gap-2"><span className="text-[13px] font-medium">Lifecycle</span><Badge tone={a.lifecycle_state === 'active' ? 'green' : 'amber'}>{a.lifecycle_state}</Badge><Badge>version {a.version}</Badge><Badge>{a.reporting_format}</Badge></div>
        <p className="mt-2 text-[12.5px] text-muted">New agents start with no tools, permissions, project access or memory layers. Editing an approved agent creates a new paused version that must pass the gates again. Smoke tests receive no memory context or production tools.</p>
        {a.lifecycle_state === 'proposed' && <Button size="sm" className="mt-3" onClick={() => setTab('config')}>Configure proposed agent</Button>}
      </Card>}
      <Tabs value={tab} onChange={t => { setTab(t); if (t !== 'runs') setParams({}) }} tabs={[{ id: 'overview', label: 'Overview' }, { id: 'runs', label: 'Runs', count: runs.data?.total }, { id: 'config', label: 'Configuration' }]} />
      {tab === 'overview' && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="min-w-0 space-y-4 lg:col-span-2">
            <div className="grid gap-3 xl:grid-cols-2">
              <Hologram slug={a.slug} compact />
              <Card>
                <SectionTitle>Conversation</SectionTitle>
                <div className="mb-3 flex flex-wrap items-center gap-2">
                  <StatusBadge status={isAvailable ? 'enabled' : a.lifecycle_state === 'active' ? a.status : a.lifecycle_state ?? a.status} />
                  <Button size="sm" disabled={!isAvailable} loading={openConversation.isPending} icon={<MessageSquarePlus className="size-4" />}
                    onClick={() => openConversation.mutate()}>New conversation</Button>
                </div>
                {sessions.isError ? <p role="status" className="text-xs text-amber">Conversation history unavailable.</p> :
                  <ul className="space-y-2">{agentSessions.slice(0, 4).map((session: any) => (
                    <li key={session.id}><Link className="block truncate text-sm hover:underline" to={`/intelligence/${session.id}`}>{session.title}</Link></li>
                  ))}</ul>}
                <VoiceStatus slug={a.slug} />
              </Card>
            </div>
            <CommandBar agent={a} disabled={!isAvailable} />
            <DomainLinks slug={a.slug} />
            <Card><SectionTitle>Give {a.name} a task</SectionTitle>
              <Textarea aria-label={`Task for ${a.name}`} rows={3} value={task} onChange={e => setTask(e.target.value)} placeholder={`e.g. ${a.slug === 'research' ? 'Research what we know about our competitors' : a.slug === 'project' ? 'Review all active projects and list risks' : 'What should I focus on this week?'}`} />
              <div className="mt-3 flex justify-end"><Button variant="primary" disabled={!task.trim() || !isAvailable} loading={run.isPending} onClick={() => run.mutate()} icon={<Play className="size-3.5" />}>Run</Button></div>
            </Card>
            <Card><SectionTitle>Instructions</SectionTitle><p className="whitespace-pre-wrap text-[13.5px] text-ink-2">{a.instructions || '—'}</p></Card>
          </div>
          <div className="space-y-6">
            <Card><SectionTitle>Performance</SectionTitle>
              <Meta items={[['Runs', a.stats.runs], ['Completed', a.stats.completed], ['Failed', a.stats.failed], ['Success rate', a.stats.runs ? `${a.stats.success_rate}%` : '—'],
                ['Average time', a.performance.avg_seconds != null ? `${a.performance.avg_seconds} s` : '—'], ['Tasks completed', a.performance.tasks_completed], ['Retries', a.performance.retries],
                ['Approvals', a.performance.approval_rate != null ? `${a.performance.approval_rate}% approved` : 'none asked'], ['Tokens', a.stats.tokens.toLocaleString()], ['Estimated cost', typeof a.stats.cost_usd === 'number' ? `$${a.stats.cost_usd.toFixed(4)} USD` : 'Unavailable']]} />
              {Object.keys(a.performance.tool_usage).length > 0 && <div className="mt-3 border-t border-line pt-3"><div className="mb-1 text-[12px] text-muted">Tools used</div>
                <ul className="space-y-1 text-[12.5px]">{Object.entries(a.performance.tool_usage).map(([n, u]: any) => <li key={n} className="flex justify-between"><span className="font-mono">{n}</span><span className="text-muted">{u.calls}{u.errors ? ` · ${u.errors} errors` : ''}</span></li>)}</ul></div>}
              <p className="mt-3 text-[11.5px] text-muted">Measured from stored runs, tool calls and approvals.</p></Card>
            <Card><SectionTitle>Access</SectionTitle>
              <Meta items={[['Model', `${prov?.name ?? 'Default provider'} · ${a.model ?? 'routed'}`], ['Max steps', a.max_steps], ['Projects', a.project_ids.length ? `${a.project_ids.length} only` : 'All'],
                ['Memory', a.memory_layers.length ? a.memory_layers.join(', ') : a.is_system ? 'All layers' : 'None assigned']]} />
              <div className="mt-3 flex flex-wrap gap-1">{a.permissions.map((p: string) => <Badge key={p} tone="green">{p}</Badge>)}</div>
            </Card>
          </div>
        </div>
      )}
      {tab === 'runs' && (runId ? <RunDetail id={+runId} onBack={() => setParams({})} /> : runs.isError ? <ErrorState error={runs.error} retry={() => runs.refetch()} /> : <RunsTable runs={runs.data?.items} onOpen={rid => setParams({ run: String(rid) })} />)}
      {tab === 'config' && <AgentEditor agent={a} inline />}
      <Confirm open={confirm} onClose={() => setConfirm(false)} onConfirm={() => del.mutate()} loading={del.isPending} title="Delete agent?">Its run history is deleted too. System agents cannot be deleted.</Confirm>
      <Confirm open={confirmRetire} onClose={() => setConfirmRetire(false)} onConfirm={() => { setConfirmRetire(false); lifecycle.mutate('retire') }} loading={lifecycle.isPending} title="Retire agent?">Retirement pauses this agent. History remains unless you separately delete it.</Confirm>
    </div>
  )
}

function RunDetail({ id, onBack }: { id: number; onBack: () => void }) {
  const q = useQuery({ queryKey: ['run', id], queryFn: () => api.get(`/agents/runs/${id}`), refetchInterval: q => ['queued', 'running'].includes(q.state.data?.status) ? 1500 : false })
  const r = q.data
  const qc = useQueryClient()
  useEffect(() => { if (r?.execution_mode === 'test' && !['queued', 'running'].includes(r.status)) qc.invalidateQueries({ queryKey: ['agents'] }) }, [r?.execution_mode, r?.status, qc])
  const [showRetry, setShowRetry] = useState(false)
  const [retryInput, setRetryInput] = useState('')
  const [retryEvidence, setRetryEvidence] = useState('')
  useEffect(() => { if (r) { setRetryInput(r.input); setRetryEvidence(r.error || (r.output ? `Previous run returned an unverified answer: ${r.output.slice(0, 1000)}` : '')) } }, [r?.id])
  const toast = useToast()
  const cancel = useMutation({ mutationFn: () => api.post(`/agents/runs/${id}/cancel`), onSuccess: () => toast('Cancelling') })
  const [, setParams] = useSearchParams()
  const retry = useMutation({ mutationFn: (body: { revised_input: string; failure_evidence: string }) => api.post(`/agents/runs/${id}/retry`, body), onSuccess: next => { toast('Evidence-based retry queued'); setParams({ run: String(next.id) }) }, onError: (e: Error) => toast(e.message, 'error') })
  const save = useMutation({ mutationFn: () => api.post(`/agents/runs/${id}/save`, { category: 'research' }), onSuccess: () => toast('Saved as a research document under Documents'), onError: (e: Error) => toast(e.message, 'error') })
  if (q.isLoading) return <Loading />
  if (q.isError) return <ErrorState error={q.error} />
  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3"><Button size="sm" variant="ghost" onClick={onBack}>← All runs</Button><StatusBadge status={r.status} />
        <span className="text-[12.5px] text-muted">Run #{r.id} · {r.provider_name ?? '—'} · {r.model ?? '—'} · {(r.tokens_in + r.tokens_out).toLocaleString()} tokens · ${(r.cost_usd ?? 0).toFixed(4)} estimated · {datetime(r.created_at)}</span>
        {['queued', 'running'].includes(r.status) ? <Button size="sm" variant="danger" className="ml-auto" icon={<Square className="size-3" />} onClick={() => cancel.mutate()}>Cancel</Button>
          : <div className="ml-auto flex gap-2">
            {r.status === 'completed' && r.output && <Button size="sm" icon={<BookmarkPlus className="size-3.5" />} loading={save.isPending} onClick={() => save.mutate()}>Save as research</Button>}
            {r.execution_mode !== 'test' && <Button size="sm" icon={<RefreshCw className="size-3.5" />} onClick={() => setShowRetry(v => !v)}>Retry with evidence</Button>}</div>}</div>
      {r.execution_mode === 'test' && <Badge tone="blue">isolated lifecycle smoke test · no tools or memory</Badge>}
      {showRetry && <Card><SectionTitle>Revise the retry</SectionTitle>
        <p className="mb-3 text-[12.5px] text-muted">Provide changed request wording and concrete evidence from the previous result. Identical retries are rejected and the new run links back to this one.</p>
        <div className="space-y-3"><Field label="Revised request"><Textarea rows={4} value={retryInput} onChange={e => setRetryInput(e.target.value)} /></Field>
          <Field label="Failure evidence and what to change"><Textarea rows={4} value={retryEvidence} onChange={e => setRetryEvidence(e.target.value)} /></Field>
          <Button size="sm" variant="primary" loading={retry.isPending} disabled={!retryInput.trim() || !retryEvidence.trim() || retryInput.trim() === r.input.trim()} onClick={() => retry.mutate({ revised_input: retryInput, failure_evidence: retryEvidence })}>Queue evidence-based retry</Button>
        </div>
      </Card>}
      {r.retry_parent && <Card><SectionTitle>Retry history</SectionTitle><p className="text-[13px] text-ink-2">This run was created from run #{r.retry_parent.id}. Supplied evidence: {r.retry_evidence}</p></Card>}
      <Card><SectionTitle>Request</SectionTitle><p className="whitespace-pre-wrap text-[14px]">{r.input}</p></Card>
      {r.error && <ErrorState error={r.error} />}
      {r.output && <Card><SectionTitle>Result</SectionTitle><div className="prose-nexus text-[14px]" dangerouslySetInnerHTML={{ __html: md(r.output) }} /></Card>}
      {r.attempts?.length > 0 && <Card><SectionTitle>Model attempts</SectionTitle>
        <p className="mb-3 text-[12.5px] text-muted">Execution state is separate from verification. A returned response is marked unverified until an evidence-based check is recorded.</p>
        <ol className="space-y-3">{r.attempts.map((a: any) => <li key={a.id} className="rounded-lg border border-line p-3">
          <div className="flex flex-wrap items-center gap-2"><Badge>Call {a.call_index}</Badge><Badge>{a.lane ?? 'route override'}</Badge><Badge>{a.status}</Badge><Badge>{a.verification_status}</Badge>
            <span className="text-[12.5px] text-muted">{a.provider_name} / {a.model} · {Number(a.tokens_in ?? 0).toLocaleString()} in, {Number(a.tokens_out ?? 0).toLocaleString()} out · ${Number(a.estimated_cost_usd ?? 0).toFixed(6)} estimated</span></div>
          {a.route_reason && <p className="mt-2 text-[12.5px] text-ink-2">Route: {a.route_reason}</p>}
          {a.failure_reason && <p className="mt-2 text-[12.5px] text-bad">{a.failure_category}: {a.failure_reason}</p>}
          {a.verification_evidence && <p className="mt-2 text-[12.5px] text-ink-2">Verification evidence: {a.verification_evidence}</p>}
        </li>)}</ol>
      </Card>}
      {r.context?.hits && <Card><SectionTitle>Context the agent was given</SectionTitle>
        <p className="mb-2 text-[12.5px] text-muted">Ranked by relevance to the request (meaning + keywords + recency), filtered by this agent's permissions and project scope{r.context.external_provider ? ', and by privacy because the provider is external' : ''}.</p>
        {r.context.project && <div className="mb-2 text-[13px]"><Badge tone="violet">project</Badge> {r.context.project.name}{r.context.project.last_session && <> · <Link className="text-accent-ink hover:underline" to={`/documents?open=${r.context.project.last_session.document_id}`}>last continuation record</Link></>}</div>}
        <ul className="space-y-1 text-[13px]">{r.context.hits.map((h: any) => (
          <li key={`${h.ref_type}${h.ref_id}`} className="flex items-center gap-2"><Badge>{h.ref_type}</Badge>
            {hrefFor(h.ref_type, h.ref_id) ? <Link to={hrefFor(h.ref_type, h.ref_id)!} className="min-w-0 flex-1 truncate hover:text-accent-ink">{h.title}</Link> : <span className="min-w-0 flex-1 truncate">{h.title}</span>}
            {h.score != null && <span className="text-[11.5px] text-muted">{Number(h.score).toFixed(2)}</span>}</li>))}</ul>
        {r.context.preferences?.length > 0 && <p className="mt-2 text-[12.5px] text-muted">Standing preferences: {r.context.preferences.map((p: any) => p.title).join(' · ')}</p>}
        {r.context.graph?.length > 0 && <p className="mt-1 text-[12.5px] text-muted">{r.context.graph.length} graph relationship(s) around the top results.</p>}
        {(r.context.withheld > 0 || r.context.excluded_privacy?.length > 0) && <p className="mt-1 text-[12.5px] text-amber">Excluded: {r.context.withheld} item(s) outside this agent's scope or not cleared for external AI{r.context.excluded_privacy?.length ? `; ${r.context.excluded_privacy.join(', ')} records` : ''}.</p>}
      </Card>}
      <Card><SectionTitle>Execution trace</SectionTitle>
        <ol className="space-y-3 border-l border-line pl-5">
          {r.steps.map((s: any, i: number) => (
            <li key={i} className="relative text-[13px]">
              <span className={cx('absolute -left-[25px] top-1 size-2 rounded-full ring-4 ring-surface', s.type === 'tool' ? 'bg-accent' : s.type === 'context' ? 'bg-info' : 'bg-ink')} />
              <div className="text-[11.5px] text-muted">{datetime(s.at)} · {s.type}</div>
              {s.type === 'context' && <div>Assembled context: {s.hits} sources, {s.preferences} preferences, {s.graph_edges} graph links{s.withheld ? `, ${s.withheld} withheld` : ''} → {s.provider}/{s.model}</div>}
              {s.type === 'model' && <div>{s.tool_calls?.length ? <>Requested {s.tool_calls.map((t: any) => <code key={t.name} className="mx-0.5 rounded bg-sunken px-1 text-[12px]">{t.name}({JSON.stringify(t.args).slice(0, 80)})</code>)}</> : 'Produced final answer'}{s.text && s.tool_calls?.length > 0 && <div className="mt-1 text-muted">{s.text.slice(0, 300)}</div>}</div>}
              {s.type === 'tool' && <div><Wrench className="mr-1 inline size-3 text-accent" /><span className="font-medium">{s.name}</span><pre className="mt-1 max-h-32 overflow-auto whitespace-pre-wrap rounded bg-sunken p-2 text-[11.5px] text-ink-2">{s.result}</pre></div>}
            </li>
          ))}
        </ol>
      </Card>
      {r.children.length > 0 && <Card><SectionTitle>Delegated runs</SectionTitle><ul className="space-y-2">{r.children.map((c: any) => (
        <li key={c.id} className="text-[13px]"><div className="flex items-center gap-2"><span className="font-medium">{c.agent_name}</span><StatusBadge status={c.status} /></div><div className="text-muted">{c.input}</div>{c.output && <div className="mt-1 line-clamp-3 text-ink-2">{c.output}</div>}</li>))}</ul></Card>}
      {r.tool_executions.length > 0 && <Card><SectionTitle>Tool audit log</SectionTitle><ul className="divide-y divide-line text-[12.5px]">{r.tool_executions.map((t: any) => (
        <li key={t.id} className="flex items-center gap-3 py-2"><span className="font-mono">{t.tool_name}</span><StatusBadge status={t.status} /><span className="text-muted">{t.duration_ms} ms</span>{t.error && <span className="truncate text-bad">{t.error}</span>}</li>))}</ul></Card>}
    </div>
  )
}

export function AgentEditor({ agent, inline, onClose }: { agent: any; inline?: boolean; onClose?: () => void }) {
  const isNew = !agent.id
  const meta = useQuery({ queryKey: ['agents', 'meta'], queryFn: () => api.get('/agents/meta') })
  const providers = useQuery({ queryKey: ['providers'], queryFn: () => api.get('/providers') })
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const [f, setF] = useState<any>({ name: '', description: '', role: '', instructions: '', system_prompt: '', style: '', reporting_format: 'structured', provider_id: '', model: '', tools: [],
    permissions: [], project_ids: [], memory_layers: [], max_steps: 6, ...agent })
  const qc = useQueryClient()
  const nav = useNavigate()
  const toast = useToast()
  const save = useMutation({
    mutationFn: () => {
      const body = { name: f.name, description: f.description, role: f.role, instructions: f.instructions, system_prompt: f.system_prompt, style: f.style, reporting_format: f.reporting_format,
        provider_id: f.provider_id ? +f.provider_id : null, model: f.model || null, tools: f.tools, permissions: f.permissions, project_ids: f.project_ids,
        memory_layers: f.memory_layers, max_steps: +f.max_steps, config: f.config ?? {} }
      return isNew ? api.post('/agents', body) : api.patch(`/agents/${agent.id}`, body)
    },
    onSuccess: a => { toast(isNew ? 'Agent created' : 'Agent saved'); qc.invalidateQueries({ queryKey: ['agents'] }); onClose?.(); if (isNew) nav(`/agents/${a.id}`) },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value })
  const toggle = (k: string, v: any) => setF({ ...f, [k]: f[k].includes(v) ? f[k].filter((x: any) => x !== v) : [...f[k], v] })
  const prov = providers.data?.find((p: any) => String(p.id) === String(f.provider_id))
  const missingPerm = (meta.data?.tools ?? []).filter((t: any) => f.tools.includes(t.name) && t.permission && !f.permissions.includes(t.permission))

  const body = (
    <div className="space-y-8">
      <section className="grid gap-4 md:grid-cols-2">
        <Field label="Name"><Input value={f.name} onChange={set('name')} /></Field>
        <Field label="Role"><Input value={f.role} onChange={set('role')} placeholder="e.g. Finance analyst" /></Field>
        <Field label="Description" className="md:col-span-2"><Input value={f.description} onChange={set('description')} /></Field>
        <Field label="Instructions" className="md:col-span-2" hint="What this agent does and how. Shared rules about grounding and secrets are always added."><Textarea rows={5} value={f.instructions} onChange={set('instructions')} /></Field>
        <Field label="System prompt" className="md:col-span-2" hint="Optional identity line; defaults to “You are {name}, {role}.”"><Textarea rows={2} value={f.system_prompt} onChange={set('system_prompt')} /></Field>
        <Field label="Communication style" className="md:col-span-2"><Input value={f.style} onChange={set('style')} placeholder="e.g. Concise, bullet points, British English" /></Field>
      </section>
      <section className="grid gap-4 md:grid-cols-2">
        <Field label="Reporting format" hint="Required output style for this agent."><Select value={f.reporting_format} onChange={set('reporting_format')}><option value="structured">Structured</option><option value="narrative">Narrative</option><option value="json">JSON</option></Select></Field>
        <div className="self-end rounded-md border border-line px-3 py-2 text-[12px] text-muted">Version {agent.version ?? 1} · {agent.lifecycle_state ?? 'proposed'}{isNew ? ' · starts paused with zero permissions' : ''}</div>
      </section>
      <section className="grid gap-4 md:grid-cols-3">
        <Field label="Provider" hint="Empty uses routing rules / default provider."><Select value={f.provider_id ?? ''} onChange={set('provider_id')}><option value="">Default</option>{providers.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
        <Field label="Model"><Input list="agent-models" value={f.model ?? ''} onChange={set('model')} placeholder="Provider default" />
          <datalist id="agent-models">{(prov?.models ?? []).map((m: string) => <option key={m} value={m} />)}</datalist></Field>
        <Field label="Max steps" hint="Model ↔ tool iterations per run."><Input type="number" min={1} max={20} value={f.max_steps} onChange={set('max_steps')} /></Field>
      </section>
      <section>
        <SectionTitle>Permissions</SectionTitle>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {Object.entries(meta.data?.permissions ?? {}).map(([k, label]: any) => (
            <label key={k} className="flex cursor-pointer items-center gap-2 rounded-md border border-line px-3 py-2 text-[13px] hover:bg-sunken/50">
              <input type="checkbox" className="accent-[#8b5cf6]" checked={f.permissions.includes(k)} onChange={() => toggle('permissions', k)} />
              <span className="flex-1">{label}</span><code className="text-[10.5px] text-muted">{k}</code></label>
          ))}
        </div>
      </section>
      <section>
        <SectionTitle>Tools</SectionTitle>
        {missingPerm.length > 0 && <div className="mb-3 rounded-md bg-amber-soft px-3 py-2 text-[12.5px] text-amber">These tools will be unavailable until the matching permission is granted: {missingPerm.map((t: any) => t.name).join(', ')}</div>}
        <div className="grid gap-2 md:grid-cols-2">
          {meta.data?.tools.filter((t: any) => t.enabled).map((t: any) => (
            <label key={t.name} className="flex cursor-pointer items-start gap-2.5 rounded-md border border-line px-3 py-2 hover:bg-sunken/50">
              <input type="checkbox" className="mt-1 accent-[#8b5cf6]" checked={f.tools.includes(t.name)} onChange={() => toggle('tools', t.name)} />
              <span className="min-w-0"><span className="flex items-center gap-1.5 font-mono text-[12.5px]">{t.name}{t.consequential && <Badge tone="amber">approval</Badge>}{t.provider !== 'builtin' && <Badge tone="blue">MCP</Badge>}</span>
                <span className="line-clamp-2 block text-[12px] text-muted">{t.description}</span></span>
            </label>
          ))}
        </div>
      </section>
      <section>
        <SectionTitle>Data handling</SectionTitle>
        <label className="flex cursor-pointer items-start gap-2.5 rounded-md border border-line px-3 py-3 hover:bg-sunken/50">
          <input type="checkbox" className="mt-1 accent-[#8b5cf6]"
            checked={!!f.config?.privacy?.sensitive_data}
            onChange={e => setF({ ...f, config: { ...(f.config ?? {}), privacy: { ...(f.config?.privacy ?? {}), sensitive_data: e.target.checked } } })} />
          <span><span className="block text-[13px] font-medium">Allow this agent to use sensitive records</span>
            <span className="block text-[12px] text-muted">Off by default. External providers also require the global sensitive-data sharing setting.</span></span>
        </label>
      </section>
      <section className="grid gap-6 md:grid-cols-2">
        <div><SectionTitle>Project access</SectionTitle><p className="-mt-1 mb-2 text-[12px] text-muted">{agent.is_system ? 'System agents can access all projects unless scoped here.' : 'No selection limits this agent to shared records. Assign projects to grant project access.'}</p>
          <div className="space-y-1">{projects.data?.map((p: any) => <label key={p.id} className="flex items-center gap-2 text-[13px]"><input type="checkbox" className="accent-[#8b5cf6]" checked={f.project_ids.includes(p.id)} onChange={() => toggle('project_ids', p.id)} />{p.name}</label>)}
            {!projects.data?.length && <p className="text-[12.5px] text-muted">No projects yet.</p>}</div></div>
        <div><SectionTitle>Memory layers</SectionTitle><p className="-mt-1 mb-2 text-[12px] text-muted">{agent.is_system ? 'System agents can access all layers unless scoped here.' : 'No selection grants no memory-layer access. Select only the layers this agent needs.'}</p>
          <div className="space-y-1">{meta.data?.memory_layers.map((l: string) => <label key={l} className="flex items-center gap-2 text-[13px] capitalize"><input type="checkbox" className="accent-[#8b5cf6]" checked={f.memory_layers.includes(l)} onChange={() => toggle('memory_layers', l)} />{l}</label>)}</div></div>
      </section>
    </div>
  )
  const actions = <Button variant="primary" disabled={!f.name.trim()} loading={save.isPending} onClick={() => save.mutate()}>{isNew ? 'Create agent' : 'Save configuration'}</Button>
  if (inline) return <Card>{body}<div className="mt-6 flex justify-end border-t border-line pt-4">{actions}</div></Card>
  return <Dialog open onClose={onClose!} title="New agent" wide footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button>{actions}</>}>{body}</Dialog>
}
