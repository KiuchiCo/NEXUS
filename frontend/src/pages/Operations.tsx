import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight } from 'lucide-react'
import { ActionCentre } from '../components/Intel'
import { Badge, Button, Card, Confirm, ErrorState, Input, Loading, Meta, PageHeader, SectionTitle, Select, StatusBadge, useToast } from '../components/ui'
import { api } from '../lib/api'
import { availableAgent, hudAccent, identity, isRosterAgent, isSynth, type RegistryAgent } from '../lib/agentIdentity'
import { datetime } from '../lib/format'

type Page<T> = { items: T[]; total: number }
type Run = {
  id: number
  agent_id: number
  agent_name: string | null
  parent_run_id: number | null
  input: string
  status: string
  provider_name: string | null
  model: string | null
  cost_usd: number | null
  created_at: string
  task_id: number | null
}
type Task = { id: number; title: string; status: string; verified: boolean | null; updated_at: string; assigned_agent_id: number | null }
type AgentStats = RegistryAgent & { stats: { completed: number; failed: number; tokens: number; cost_usd?: number } }
type ToolCall = { id: number; tool_name: string; status: string; created_at: string; run_id: number | null }
type Check = { key: string; label: string; status: string; detail: string; checked_at: string; href?: string }
const RUN_STATES = ['queued', 'running', 'completed', 'failed', 'timed_out', 'cancelled']
const TASK_STATES = ['proposed', 'todo', 'in_progress', 'blocked', 'done', 'cancelled']
const LIMIT = 24
const runHref = (run: Run) => `/agents/${run.agent_id}?run=${run.id}`

export function LiveOperations() {
  const [view, setView] = useState('runs')
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState<Run>()
  const qc = useQueryClient()
  const toast = useToast()
  const agents = useQuery({ queryKey: ['agents'], queryFn: () => api.get<RegistryAgent[]>('/agents') })
  const runs = useQuery({
    queryKey: ['runs', 'operations', status, page],
    queryFn: () => api.get<Page<Run>>('/agents/runs', { status, limit: LIMIT, offset: page * LIMIT }),
    enabled: view === 'runs', refetchInterval: 12000,
  })
  const tasks = useQuery({
    queryKey: ['tasks', 'operations', status, page],
    queryFn: () => api.get<Page<Task>>('/tasks', { status, limit: LIMIT, offset: page * LIMIT }),
    enabled: view === 'tasks', refetchInterval: 12000,
  })
  const cancel = useMutation({
    mutationFn: (id: number) => api.post(`/agents/runs/${id}/cancel`),
    onSuccess: () => {
      setSelected(undefined)
      toast('Run cancellation requested')
      qc.invalidateQueries({ queryKey: ['runs'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
    onError: (error: Error) => toast(error.message, 'error'),
  })

  const active = view === 'runs' ? runs : tasks
  const matches = (title: string, agent: string) => `${title} ${agent}`.toLowerCase().includes(search.trim().toLowerCase())
  const shownRuns = view === 'runs' ? runs.data?.items.filter(run => matches(run.input, run.agent_name ?? '')) : []
  const shownTasks = view === 'tasks' ? tasks.data?.items.filter(task => matches(task.title, agents.data?.find(agent => agent.id === task.assigned_agent_id)?.name ?? '')) : []
  return (
    <div className="hud space-y-4" style={hudAccent('orchestrator')}>
      <PageHeader title="Live Operations" actions={<>
        <Link className="hud-shortcut" to="/activity">Audit and tool calls</Link>
        <Link className="hud-shortcut" to="/settings?tab=system">Execution controls</Link>
      </>} />
      <div className="flex flex-wrap gap-2">
        <Select className="w-auto" aria-label="Record type" value={view} onChange={e => { setView(e.target.value); setStatus(''); setPage(0) }}>
          <option value="runs">Agent runs</option><option value="tasks">Tasks</option>
        </Select>
        <Select className="w-auto" aria-label="Status" value={status} onChange={e => { setStatus(e.target.value); setPage(0) }}>
          <option value="">All statuses</option>
          {(view === 'runs' ? RUN_STATES : TASK_STATES).map(value => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}
        </Select>
        <Input className="max-w-xs" value={search} onChange={e => setSearch(e.target.value)} aria-label="Filter this page of records" placeholder="Filter this page" />
      </div>
      {active.isError ? <ErrorState error={active.error} retry={() => active.refetch()} /> : active.isLoading ? <Loading /> :
        <Card>
          <SectionTitle>{view === 'runs' ? 'Agent runs' : 'Task outcomes'}</SectionTitle>
          {!shownRuns?.length && !shownTasks?.length && <p className="text-sm text-muted">{search ? 'No matches on this page.' : 'No records for this status.'}</p>}
          <ul className="divide-y divide-line">
            {shownRuns?.map(run => (
              <li key={run.id} className="grid min-w-0 gap-2 py-3 sm:grid-cols-[minmax(0,1fr)_auto]">
                <div className="min-w-0">
                  <Link className="block break-words hover:underline" to={runHref(run)}>{run.input}</Link>
                  <p className="mt-0.5 break-words text-xs text-ink-2">
                    {[run.agent_name ?? 'Unknown agent', run.provider_name, run.model, datetime(run.created_at),
                      typeof run.cost_usd === 'number' && run.model ? `Est. $${run.cost_usd.toFixed(4)} USD` : null].filter(Boolean).join(' · ')}
                  </p>
                  {run.task_id && <Link className="hud-accent text-xs hover:underline" to={`/tasks?open=${run.task_id}`}>Linked task and verification ↗</Link>}
                </div>
                <div className="flex flex-wrap items-center justify-end gap-2">
                  <StatusBadge status={run.status} />
                  {['queued', 'running'].includes(run.status) && <Button size="sm" onClick={() => setSelected(run)}>Cancel run</Button>}
                </div>
              </li>
            ))}
            {shownTasks?.map(task => (
              <li key={task.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <div className="min-w-0"><Link to={`/tasks?open=${task.id}`} className="break-words hover:underline">{task.title}</Link>
                  <p className="text-xs text-ink-2">{agents.data?.find(agent => agent.id === task.assigned_agent_id)?.name ?? (task.assigned_agent_id ? 'Assigned agent unavailable' : 'Unassigned')} · {datetime(task.updated_at)}</p></div>
                <div className="flex flex-wrap gap-2"><StatusBadge status={task.status === 'proposed' ? 'pending_approval' : task.status} />
                  {task.status === 'done' && <Badge tone={task.verified === true ? 'green' : 'amber'}>{task.verified === true ? 'Verified' : 'Verification unavailable'}</Badge>}</div>
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3">
            <span className="text-xs text-muted">{active.data?.total.toLocaleString()} records · page {page + 1}</span>
            <div className="flex gap-2">
              <Button size="sm" disabled={page === 0} onClick={() => setPage(p => p - 1)}>Newer</Button>
              <Button size="sm" disabled={(page + 1) * LIMIT >= (active.data?.total ?? 0)} onClick={() => setPage(p => p + 1)}>Older</Button>
            </div>
          </div>
        </Card>}
      <ActionCentre title="Approvals and blockers" />
      <Confirm open={!!selected} title="Cancel this run?" loading={cancel.isPending} onClose={() => setSelected(undefined)}
        onConfirm={() => { if (selected && !cancel.isPending) cancel.mutate(selected.id) }}>
        The execution record remains available in the run history.
      </Confirm>
    </div>
  )
}

export function AgentNetwork() {
  const agents = useQuery({ queryKey: ['agents'], queryFn: () => api.get<RegistryAgent[]>('/agents'), refetchInterval: 30000 })
  const runs = useQuery({ queryKey: ['runs', 'network'], queryFn: () => api.get<Page<Run>>('/agents/runs', { limit: 100 }), refetchInterval: 12000 })
  const items = runs.data?.items ?? []
  const byId = new Map(items.map(run => [run.id, run]))
  const delegates = items.filter(run => run.parent_run_id !== null)
  return (
    <div className="hud space-y-4" style={hudAccent('orchestrator')}>
      <PageHeader title="Agent Network" actions={<Link to="/agents" className="hud-shortcut">Agent Headquarters</Link>} />
      {agents.isError ? <ErrorState error={agents.error} retry={() => agents.refetch()} /> : agents.isLoading ? <Loading /> :
        <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {agents.data?.filter(isRosterAgent).map(agent => {
            const { Icon } = identity(agent.slug)
            const active = items.filter(run => run.agent_id === agent.id && ['queued', 'running'].includes(run.status)).length
            return <li key={agent.id} className="hud" style={hudAccent(agent.slug)}>
              <Link className="hud-panel block h-full p-4 hover:brightness-125" to={`/agents/${agent.id}`}>
                <Icon aria-hidden="true" className="hud-accent mb-2 size-6" />
                <h2 className="text-base">{agent.name}</h2>
                <p className="text-xs text-ink-2">{agent.role}</p>
                <div className="mt-2 flex flex-wrap gap-2"><StatusBadge status={availableAgent(agent) ? 'enabled' : agent.status} />
                  {runs.isSuccess && <Badge>{active} active in sample</Badge>}</div>
              </Link>
            </li>
          })}
        </ul>}
      <Card>
        <SectionTitle>Recorded delegations</SectionTitle>
        <p className="mb-3 text-xs text-muted">Delegation paths from the latest 100 run records.</p>
        {runs.isError ? <ErrorState error={runs.error} retry={() => runs.refetch()} /> : runs.isLoading ? <Loading /> : !delegates.length ?
          <p className="text-sm text-muted">No delegations in the recent runs.</p> :
          <ul className="divide-y divide-line">
            {delegates.map(run => {
              const source = byId.get(run.parent_run_id!)
              return <li key={run.id} className="py-3">
                <div className="flex flex-wrap items-center gap-2">
                  {source ? <Link to={runHref(source)} className="hover:underline">{source.agent_name ?? `Run #${source.id}`}</Link> :
                    <span className="text-ink-2">Parent run #{run.parent_run_id}</span>}
                  <ArrowRight aria-hidden="true" className="hud-accent size-4" /><span className="sr-only">delegated to</span>
                  <Link to={runHref(run)} className="hover:underline">{run.agent_name ?? `Run #${run.id}`}</Link>
                  <StatusBadge status={run.status} />
                </div>
                <p className="mt-1 break-words text-xs text-muted">{run.input} · {datetime(run.created_at)}</p>
              </li>
            })}
          </ul>}
      </Card>
      <Link className="hud-shortcut" to="/operations">See blockers and workload in Live Operations</Link>
    </div>
  )
}

export function SystemIntelligence() {
  const agents = useQuery({ queryKey: ['agents'], queryFn: () => api.get<AgentStats[]>('/agents'), refetchInterval: 30000 })
  const tools = useQuery({ queryKey: ['activity', 'tools', 'system'], queryFn: () => api.get<Page<ToolCall>>('/tools/executions', { limit: 20 }), refetchInterval: 30000 })
  const diagnostics = useMutation({ mutationFn: () => api.get<{ checks: Check[] }>('/system/diagnostics') })
  const roster = agents.data?.filter(agent => !isSynth(agent))
  const totals = roster?.reduce((sum, agent) => ({
    completed: sum.completed + agent.stats.completed,
    failed: sum.failed + agent.stats.failed,
    tokens: sum.tokens + agent.stats.tokens,
    cost: sum.cost + (agent.stats.cost_usd ?? 0),
  }), { completed: 0, failed: 0, tokens: 0, cost: 0 })

  return (
    <div className="hud space-y-4" style={hudAccent('orchestrator')}>
      <PageHeader title="System Intelligence" actions={<>
        <Link className="hud-shortcut" to="/operations">Live Operations</Link>
        <Link className="hud-shortcut" to="/settings?tab=system">System settings</Link>
      </>} />
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <SectionTitle>Recorded model usage</SectionTitle>
          {agents.isError ? <ErrorState error={agents.error} retry={() => agents.refetch()} /> : !totals ? <Loading /> :
            <Meta items={[
              ['Enabled registry entries', roster?.filter(availableAgent).length],
              ['Completed runs', totals.completed], ['Failed runs', totals.failed],
              ['Completion rate', totals.completed + totals.failed ? `${Math.round(100 * totals.completed / (totals.completed + totals.failed))}% of completed or failed runs` : '—'],
              ['Recorded tokens', totals.tokens.toLocaleString()],
              ['Estimated cost', roster?.some(agent => typeof agent.stats.cost_usd === 'number') ? `$${totals.cost.toFixed(4)} USD` : 'Unavailable'],
            ]} />}
          <p className="mt-3 text-xs text-muted">Registry statistics cover stored runs. Host resource usage, agent uptime and provider latency require telemetry.</p>
        </Card>
        <Card>
          <SectionTitle>Recent tool failures</SectionTitle>
          <p className="mb-3 text-xs text-muted">From the latest 20 recorded tool calls.</p>
          {tools.isError ? <ErrorState error={tools.error} retry={() => tools.refetch()} /> : !tools.data ? <Loading /> :
            <ul className="space-y-2">
              {!tools.data.items.some(tool => tool.status === 'error' || tool.status === 'denied') && <li className="text-sm text-muted">{tools.data.total ? 'No failures or denials in this sample.' : 'No calls recorded.'}</li>}
              {tools.data.items.filter(tool => tool.status === 'error' || tool.status === 'denied').map(tool => (
                <li key={tool.id} className="flex flex-wrap items-center gap-2 border-b border-line pb-2 text-xs">
                  <span className="break-all">{tool.tool_name}</span><StatusBadge status={tool.status} />
                  <span className="text-muted">{datetime(tool.created_at)}</span>
                </li>
              ))}
            </ul>}
        </Card>
      </div>
      <Card>
        <SectionTitle action={<Button size="sm" loading={diagnostics.isPending} onClick={() => diagnostics.mutate()}>Run system checks</Button>}>Service diagnostics</SectionTitle>
        {diagnostics.isError ? <ErrorState error={diagnostics.error} retry={() => diagnostics.mutate()} /> :
          !diagnostics.data ? <p className="text-sm text-muted">Check NEXUS services, providers and background jobs on demand.</p> :
          <ul className="divide-y divide-line">
            {diagnostics.data.checks.map(check => (
              <li key={check.key} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <div className="min-w-0"><p>{check.label}</p><p className="break-words text-xs text-muted">{check.detail} · {datetime(check.checked_at)}</p></div>
                {check.href ? <Link to={check.href}><StatusBadge status={check.status} /></Link> : <StatusBadge status={check.status} />}
              </li>
            ))}
          </ul>}
      </Card>
    </div>
  )
}
