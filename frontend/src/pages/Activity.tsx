import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Activity as ActivityIcon, Search } from 'lucide-react'
import { api } from '../lib/api'
import { datetime, hrefFor } from '../lib/format'
import { Badge, Button, Card, cx, EmptyState, ErrorState, Input, Loading, PageHeader, Select, Tabs } from '../components/ui'

const DOMAINS = ['', 'memory.', 'task.', 'project.', 'decision.', 'document.', 'agent.', 'tool.', 'graph.', 'integration.', 'workflow.', 'approval.', 'provider.', 'security.', 'system.', 'settings.']

export default function Activity() {
  const [tab, setTab] = useState<'events' | 'tools'>('events')
  const [f, setF] = useState({ type: '', level: '', actor: '', q: '', project_id: '', days: '' })
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const [page, setPage] = useState(0)
  const q = useQuery({ queryKey: ['activity', f, page], queryFn: () => { const { days, ...rest } = f; return api.get('/activity', { ...rest, since: days ? new Date(Date.now() - +days * 864e5).toISOString() : '', limit: 50, offset: page * 50 }) }, enabled: tab === 'events' })
  const tools = useQuery({ queryKey: ['activity', 'tools', page], queryFn: () => api.get('/tools/executions', { limit: 50, offset: page * 50 }), enabled: tab === 'tools' })
  const data = tab === 'events' ? q : tools
  return (
    <>
      <PageHeader eyebrow="Audit trail" title="Activity" description="Every memory change, agent run, tool call, integration and system event, recorded with its actor. Secrets are redacted before logging." />
      <Tabs value={tab} onChange={t => { setTab(t); setPage(0) }} tabs={[{ id: 'events', label: 'Events' }, { id: 'tools', label: 'Tool calls' }]} />
      {tab === 'events' && (
        <div className="mb-4 flex flex-wrap gap-2">
          <div className="relative min-w-60 flex-1"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
            <Input className="pl-9" placeholder="Search summaries" value={f.q} onChange={e => { setF({ ...f, q: e.target.value }); setPage(0) }} /></div>
          <Select className="w-40" value={f.type} onChange={e => { setF({ ...f, type: e.target.value }); setPage(0) }} aria-label="Domain">{DOMAINS.map(d => <option key={d} value={d}>{d ? d.slice(0, -1) : 'All domains'}</option>)}</Select>
          <Select className="w-32" value={f.level} onChange={e => { setF({ ...f, level: e.target.value }); setPage(0) }} aria-label="Level"><option value="">Any level</option><option>info</option><option>warn</option><option>error</option></Select>
          <Select className="w-44" value={f.project_id} onChange={e => { setF({ ...f, project_id: e.target.value }); setPage(0) }} aria-label="Project"><option value="">All projects</option>{projects.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select>
          <Select className="w-32" value={f.days} onChange={e => { setF({ ...f, days: e.target.value }); setPage(0) }} aria-label="Date"><option value="">Any time</option><option value="1">Last 24 h</option><option value="7">Last 7 days</option><option value="30">Last 30 days</option></Select>
          <Select className="w-36" value={f.actor} onChange={e => { setF({ ...f, actor: e.target.value }); setPage(0) }} aria-label="Actor"><option value="">Any actor</option><option value="user">You</option><option value="agent:">Agents</option><option value="workflow:">Workflows</option><option value="system">System</option></Select>
        </div>
      )}
      {data.isLoading ? <Loading /> : data.isError ? <ErrorState error={data.error} /> : !data.data.items.length ? <EmptyState icon={<ActivityIcon className="size-7" />} title="Nothing recorded yet" /> : (
        <Card pad={false}>
          <ul className="divide-y divide-line">
            {tab === 'events' ? data.data.items.map((a: any) => (
              <li key={a.id} className="grid grid-cols-[130px_1fr] gap-4 px-5 py-2.5 text-[13px] md:grid-cols-[150px_170px_1fr_130px]">
                <span className="text-[12px] text-muted">{datetime(a.created_at)}</span>
                <span className="hidden md:block"><code className={cx('text-[11.5px]', a.level === 'error' ? 'text-bad' : a.level === 'warn' ? 'text-amber' : 'text-ink-2')}>{a.type}</code></span>
                <span className="min-w-0">{hrefFor(a.entity_type, a.entity_id) ? <Link className="hover:text-accent" to={hrefFor(a.entity_type, a.entity_id)!}>{a.summary}</Link> : a.summary}</span>
                <span className="hidden truncate text-right text-[12px] text-muted md:block">{a.actor}</span>
              </li>
            )) : data.data.items.map((t: any) => (
              <li key={t.id} className="grid grid-cols-[150px_1fr_auto] items-center gap-4 px-5 py-2.5 text-[13px]">
                <span className="text-[12px] text-muted">{datetime(t.created_at)}</span>
                <span className="min-w-0"><code className="text-[12px]">{t.tool_name}</code> <span className="truncate text-[12px] text-muted">{JSON.stringify(t.args).slice(0, 100)}</span>
                  {t.error && <div className="truncate text-[12px] text-bad">{t.error}</div>}</span>
                <span className="flex items-center gap-2">{t.run_id && <Badge>run #{t.run_id}</Badge>}<Badge tone={t.status === 'ok' ? 'green' : t.status === 'denied' || t.status === 'error' ? 'red' : 'amber'}>{t.status}</Badge></span>
              </li>
            ))}
          </ul>
          <div className="flex items-center justify-between border-t border-line px-5 py-2.5 text-[12.5px] text-muted">
            <span>{data.data.total.toLocaleString()} total</span>
            <div className="flex gap-2"><Button size="sm" disabled={!page} onClick={() => setPage(p => p - 1)}>Newer</Button><Button size="sm" disabled={(page + 1) * 50 >= data.data.total} onClick={() => setPage(p => p + 1)}>Older</Button></div>
          </div>
        </Card>
      )}
    </>
  )
}
