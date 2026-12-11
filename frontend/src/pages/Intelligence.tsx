import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AudioLines, BookmarkPlus, ChevronDown, Copy, Eye, History, ListChecks, Loader2, MessageSquarePlus, RotateCcw, Send, Sparkles, Square, Trash2, Wrench } from 'lucide-react'
import { api } from '../lib/api'
import { availableAgent, hudAccent, isSynth, type RegistryAgent } from '../lib/agentIdentity'
import { useSummoning } from '../lib/useSummoning'
import { VoiceStatus } from '../components/Hud'
import { Elapsed, progressText } from './Home'
import { ActionCentre, BriefingPanel, PlannerDialog, ResumeDialog, useActionState } from '../components/Intel'
import { ago, hrefFor, md } from '../lib/format'
import { Badge, Button, cx, Dialog, EmptyState, Field, IconButton, Input, Loading, Select, StatusBadge, Toggle, useToast } from '../components/ui'
import { speak } from '../lib/voice'

export default function Intelligence() {
  const { id } = useParams()
  const [params, setParams] = useSearchParams()
  const nav = useNavigate()
  const qc = useQueryClient()
  const toast = useToast()
  const convs = useQuery({ queryKey: ['conversations'], queryFn: () => api.get('/ai/conversations') })
  const create = useMutation({
    mutationFn: () => api.post('/ai/conversations', {}),
    onSuccess: c => { qc.invalidateQueries({ queryKey: ['conversations'] }); nav(`/intelligence/${c.id}`) },
  })
  const pending = useRef(false)
  const [dialog, setDialog] = useState<'resume' | 'plan' | null>(null)
  const [find, setFind] = useState('')
  const sessions = (convs.data ?? []).filter((c: any) => !find || c.title.toLowerCase().includes(find.toLowerCase()))

  // ?ask=… from Home / palette: open a fresh session and send it once.
  useEffect(() => {
    const ask = params.get('ask')
    if (!ask || pending.current) return
    pending.current = true
    api.post('/ai/conversations', {}).then(async c => {
      await api.post(`/ai/conversations/${c.id}/messages`, { content: ask })
      qc.invalidateQueries({ queryKey: ['conversations'] })
      setParams({})
      nav(`/intelligence/${c.id}`, { replace: true })
    }).catch(e => toast(e.message, 'error')).finally(() => { pending.current = false })
  }, [params, nav, qc, setParams, toast])

  return (
    <div className="-mt-4 -mb-10 grid h-[calc(100dvh-4rem-env(safe-area-inset-top))] grid-cols-[minmax(0,1fr)] md:grid-cols-[225px_minmax(0,1fr)] md:-mx-6">
      <aside className="hidden flex-col border-r border-line md:flex">
        <div className="flex items-center justify-between px-4 pb-2 pt-6">
          <h2 className="font-semibold text-[18px]">Sessions</h2>
          <IconButton label="New session" onClick={() => create.mutate()}><MessageSquarePlus className="size-4" /></IconButton>
        </div>
        <div className="px-3 pb-2"><Input value={find} onChange={e => setFind(e.target.value)} placeholder="Search sessions" aria-label="Search sessions" className="h-8 text-[12.5px]" /></div>
        <div className="flex-1 overflow-y-auto px-2 pb-4">
          {convs.isLoading && <Loading />}
          {sessions.map((c: any) => (
            <Link key={c.id} to={`/intelligence/${c.id}`}
              className={cx('block rounded-md px-2.5 py-2 text-[13px]', String(c.id) === id ? 'bg-surface ring-1 ring-line' : 'hover:bg-sunken')}>
              <div className="truncate text-ink">{c.title}</div>
              <div className="flex items-center gap-1.5 text-[11.5px] text-muted">{ago(c.updated_at)}{!c.retain && <Badge>transient</Badge>}
                {c.external_id && <Badge tone="violet">{c.external_id.startsWith('claude-code:') ? 'Claude Code' : 'Claude'}</Badge>}</div>
            </Link>
          ))}
          {convs.data?.length === 0 && <p className="px-2.5 py-3 text-[12.5px] text-muted">No sessions yet.</p>}
        </div>
      </aside>
      <section className="flex min-h-0 flex-col">
        {id ? <Conversation key={id} id={+id} /> : (
          <div className="flex-1 overflow-y-auto p-8">
            <div className="mx-auto max-w-4xl">
              <div className="flex flex-wrap items-end justify-between gap-4">
                <div><div className="mb-1 text-[11.5px] font-medium uppercase tracking-[0.12em] text-accent-ink">Intelligence</div>
                  <h1 className="text-[32px]">Where your work stands</h1>
                  <p className="mt-1 max-w-xl text-[13.5px] text-muted">Everything here is computed from your projects, tasks, decisions, memories, agents and automations. Each item links to the records it rests on.</p></div>
                <div className="flex flex-wrap gap-2">
                  <Button onClick={() => setDialog('resume')} icon={<History className="size-4" />}>Resume work</Button>
                  <Button onClick={() => setDialog('plan')} icon={<ListChecks className="size-4" />}>Plan something</Button>
                  <Button variant="primary" loading={create.isPending} onClick={() => create.mutate()} icon={<MessageSquarePlus className="size-4" />}>Ask J.A.R.V.I.S.</Button>
                </div>
              </div>
              <section className="mt-6 md:hidden">
                <h2 className="mb-2 text-[15px] font-semibold">Sessions</h2>
                <Input value={find} onChange={e => setFind(e.target.value)} placeholder="Search sessions" aria-label="Search sessions" />
                <ul className="mt-2 divide-y divide-line/70 rounded-xl border border-line">
                  {sessions.slice(0, find ? 30 : 6).map((c: any) => (
                    <li key={c.id}><Link to={`/intelligence/${c.id}`} className="flex items-center gap-2 px-3 py-3">
                      <span className="min-w-0 flex-1 truncate text-[14px]">{c.title}</span><span className="text-[12px] text-muted">{ago(c.updated_at)}</span></Link></li>))}
                  {!sessions.length && <li className="px-3 py-3 text-[13px] text-muted">{find ? 'No matching sessions.' : 'No sessions yet.'}</li>}
                </ul>
              </section>
              <Overview />
              <div className="mt-6 grid gap-6 2xl:grid-cols-2">
                <ActionCentre limit={7} />
                <BriefingPanel />
              </div>
              <h2 className="mt-10 text-[17px] font-semibold">What NEXUS has noticed</h2>
              <p className="text-[13px] text-muted">Recommendations from patterns in your records. Dismiss what does not help; it comes back only if the situation changes.</p>
              <Insights />
              {dialog === 'resume' && <ResumeDialog onClose={() => setDialog(null)} />}
              {dialog === 'plan' && <PlannerDialog onClose={() => setDialog(null)} />}
            </div>
          </div>
        )}
      </section>
    </div>
  )
}

const SUGGESTIONS = ['What do you know about my current projects?', 'Summarise recent decisions and their rationale',
  'Which tasks are blocked or overdue, and what should I do first?', 'What have I told you about my preferences?']

function Conversation({ id }: { id: number }) {
  const qc = useQueryClient()
  const nav = useNavigate()
  const toast = useToast()
  const conv = useQuery({ queryKey: ['conversation', id], queryFn: () => api.get(`/ai/conversations/${id}`),
    refetchInterval: q => (q.state.data?.active_runs?.length ? 2000 : false) })
  const agents = useQuery({ queryKey: ['agents'], queryFn: () => api.get<RegistryAgent[]>('/agents') })
  const voiceConfig = useQuery({ queryKey: ['voice-config'], queryFn: () => api.get('/voice/config') })
  const currentAgent = agents.data?.find(agent => agent.id === conv.data?.agent_id)
  const currentSlug = currentAgent?.slug ?? 'orchestrator'
  const summoning = useSummoning(currentSlug)
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => api.get('/projects') })
  const [text, setText] = useState(() => localStorage.getItem(`nexus.draft.${id}`) ?? '')
  useEffect(() => { if (text) localStorage.setItem(`nexus.draft.${id}`, text); else localStorage.removeItem(`nexus.draft.${id}`) }, [id, text])
  const [preview, setPreview] = useState(false)
  const bottom = useRef<HTMLDivElement>(null)

  const send = useMutation({
    mutationFn: (content: string) => api.post(`/ai/conversations/${id}/messages`, { content, agent_id: conv.data?.agent_id ?? undefined }),
    onSuccess: () => { setText(''); qc.invalidateQueries({ queryKey: ['conversation', id] }); qc.invalidateQueries({ queryKey: ['conversations'] }) },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  const patch = useMutation({
    mutationFn: (body: any) => api.patch(`/ai/conversations/${id}`, body),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['conversation', id] }); qc.invalidateQueries({ queryKey: ['conversations'] }) },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  const del = useMutation({ mutationFn: () => api.del(`/ai/conversations/${id}`), onSuccess: () => { qc.invalidateQueries({ queryKey: ['conversations'] }); nav('/intelligence') } })
  const extract = useMutation({ mutationFn: () => api.post(`/ai/conversations/${id}/extract`), onSuccess: r => toast(r.memories.length ? `${r.memories.length} memories extracted and queued for review` : 'Nothing durable to remember in this session'), onError: (e: Error) => toast(e.message, 'error') })
  const cancel = useMutation({ mutationFn: (rid: number) => api.post(`/agents/runs/${rid}/cancel`), onSuccess: () => toast('Run cancelled') })

  const msgs = conv.data?.messages ?? []
  const active = conv.data?.active_runs ?? []
  useEffect(() => { bottom.current?.scrollIntoView?.({ block: 'nearest' }) }, [msgs.length, active.length])
  const lastAutoSpoken = useRef<number | null>(null)
  useEffect(() => {
    const latest = [...msgs].reverse().find((m: any) => m.role === 'assistant')
    if (lastAutoSpoken.current === null) { lastAutoSpoken.current = latest?.id ?? 0; return }
    if (!latest || latest.id === lastAutoSpoken.current) return
    lastAutoSpoken.current = latest.id
    if (voiceConfig.data?.enabled && voiceConfig.data?.auto_speak) {
      speak(latest.content, latest.run?.agent_id ? (agents.data?.find(a => a.id === latest.run.agent_id)?.slug ?? currentSlug) : currentSlug)
        .catch((e: Error) => toast(e.message, 'error'))
    }
  }, [msgs, voiceConfig.data, agents.data, currentSlug, toast])

  function sendText() {
    if (!text.trim() || send.isPending || summoning.busy) return
    if (!summoning.handle(text)) {
      summoning.reset()
      send.mutate(text.trim())
    }
  }

  if (conv.isLoading) return <Loading />
  if (conv.isError) return <div className="p-8"><EmptyState title="Session not found" action={<Button onClick={() => nav('/intelligence')}>Back</Button>} /></div>
  const c = conv.data
  const selectedAgentId = c.agent_id && agents.data?.find((a: any) => a.id === c.agent_id)?.slug !== 'orchestrator'
    ? String(c.agent_id) : ''

  return (
    <div className="hud flex min-h-0 flex-1 flex-col" style={hudAccent(currentSlug)}>
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3 md:px-6">
        {currentAgent && <Link to={`/agents/${currentAgent.id}`} className="hud-accent text-xs hover:underline">{currentAgent.name} workspace</Link>}
        <Link to="/intelligence" className="text-[13px] text-accent-ink md:hidden" aria-label="Back to Intelligence">← Back</Link>
        <h1 className="min-w-0 flex-1 truncate font-semibold text-[19px]">{c.title}</h1>
        <Select className="order-last h-8 w-full text-[12.5px] sm:order-none sm:w-48" value={c.project_id ?? ''} onChange={e => patch.mutate({ project_id: e.target.value ? +e.target.value : null })} aria-label="Project context">
          <option value="">No project context</option>
          {projects.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </Select>
        <div title="Transient sessions are not indexed into memory and can be purged in Settings → Data">
          <Toggle checked={c.retain} onChange={v => patch.mutate({ retain: v })} label="Retain" />
        </div>
        <Button size="sm" variant="ghost" loading={extract.isPending} disabled={!msgs.length} onClick={() => extract.mutate()}>Extract memories</Button>
        <IconButton label="Delete session" onClick={() => del.mutate()}><Trash2 className="size-4" /></IconButton>
      </div>

      <div className="flex-1 overflow-y-auto px-6 py-6">
        <div className="mx-auto max-w-3xl space-y-6">
          {!msgs.length && !active.length && (
            <div className="py-10 text-center">
              <p className="mb-4 font-semibold text-[20px] text-ink-2">What would you like to know?</p>
              <div className="mx-auto grid max-w-xl gap-2 sm:grid-cols-2">
                {SUGGESTIONS.map(s => (
                  <button key={s} onClick={() => send.mutate(s)} className="rounded-md border border-line bg-surface px-3 py-2.5 text-left text-[13px] text-ink-2 hover:border-accent/40 hover:text-ink">{s}</button>
                ))}
              </div>
            </div>
          )}
          {msgs.map((m: any) => <MessageView key={m.id} m={m} convId={id} agents={agents.data ?? []} voiceEnabled={!!voiceConfig.data?.enabled} />)}
          {active.map((r: any) => <LiveRun key={r.id} runId={r.id} onCancel={() => cancel.mutate(r.id)} />)}
          <div ref={bottom} />
        </div>
      </div>

      <form className="border-t border-line bg-canvas px-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] pt-3 md:px-6 md:py-4" onSubmit={e => { e.preventDefault(); sendText() }}>
        <div className="mx-auto max-w-3xl">
          <div className="rounded-lg border border-line bg-surface shadow-[var(--shadow-card)] focus-within:border-accent focus-within:ring-2 focus-within:ring-accent/15">
            <textarea value={text} onChange={e => setText(e.target.value)} rows={2} aria-label="Message or summon an agent" placeholder="Send a message or summon an agent…"
              onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); sendText() } }}
              className="block w-full resize-none bg-transparent px-4 pt-3 text-[14px] outline-none placeholder:text-muted/70" />
            <div className="flex items-center gap-2 px-3 pb-2.5">
              <Select className="h-8 min-w-0 flex-1 text-[12.5px] sm:w-52 sm:flex-none" value=""
                onChange={e => { if (e.target.value) summoning.switchTo(e.target.value) }} disabled={summoning.busy || send.isPending || agents.isError}
                aria-label="Switch agent workspace">
                <option value="">Switch workspace…</option>
                {agents.data?.filter(agent => agent.slug !== currentSlug && availableAgent(agent) && !isSynth(agent)).map(agent =>
                  <option key={agent.id} value={agent.name}>{agent.name}</option>
                )}
              </Select>
              <Button type="button" size="sm" variant="ghost" icon={<Eye className="size-3.5" />} disabled={!text.trim()} onClick={() => setPreview(true)} aria-label="Preview context"><span className="hidden sm:inline">Preview context</span></Button>
              <Button type="submit" size="sm" variant="primary" className="ml-auto" loading={send.isPending || summoning.busy} disabled={!text.trim()} icon={<Send className="size-3.5" />}>Send</Button>
            </div>
          </div>
          {summoning.error && <p className="mt-2 text-sm text-amber" role="alert">{summoning.error}</p>}
          <div className="flex flex-wrap items-start justify-between gap-x-4">
            <p className="mt-1.5 text-[11.5px] text-muted">Enter to send · Shift+Enter for a new line</p>
            <VoiceStatus slug={currentSlug} />
          </div>
        </div>
      </form>
      {preview && <ContextPreview query={text} agentId={selectedAgentId} projectId={c.project_id} onClose={() => setPreview(false)} />}
    </div>
  )
}

function MessageView({ m, convId, agents, voiceEnabled }: { m: any; convId: number; agents: any[]; voiceEnabled: boolean }) {
  const toast = useToast()
  const [open, setOpen] = useState(false)
  const [remember, setRemember] = useState(false)
  if (m.role === 'user') {
    return <div className="flex justify-end"><div className="max-w-[85%] whitespace-pre-wrap rounded-lg bg-ink px-4 py-2.5 text-[14px] text-canvas">{m.content}</div></div>
  }
  const r = m.run
  const agent = agents.find(a => a.id === r?.agent_id)
  const slug = agent?.slug ?? 'orchestrator'
  const tools = (r?.steps ?? []).filter((s: any) => s.type === 'tool')
  return (
    <div className="group">
      <div className="mb-1.5 flex items-center gap-2 text-[12px] text-muted">
        <span className="font-medium text-accent">{agent?.name ?? 'NEXUS'}</span>
        {r && <span>{r.provider} · {r.model}</span>}
        {r?.status === 'failed' && <StatusBadge status="failed" />}
      </div>
      <div className={cx('prose-nexus text-[14.5px]', r?.status === 'failed' && 'text-bad')} dangerouslySetInnerHTML={{ __html: md(m.content) }} />
      <div className="mt-2 flex items-center gap-1 opacity-70 transition-opacity group-hover:opacity-100">
        {r && <Button size="sm" variant="ghost" onClick={() => setOpen(o => !o)} icon={<ChevronDown className={cx('size-3.5 transition-transform', open && 'rotate-180')} />}>
          {r.context?.hits?.length ?? 0} sources · {tools.length} tool calls · {(r.tokens_in + r.tokens_out).toLocaleString()} tokens
        </Button>}
        <Button size="sm" variant="ghost" icon={<BookmarkPlus className="size-3.5" />} onClick={() => setRemember(true)}>Remember</Button>
        {voiceEnabled && <Button size="sm" variant="ghost" icon={<AudioLines className="size-3.5" />} onClick={() => speak(m.content, slug).catch((e: Error) => toast(e.message, 'error'))}>Read aloud</Button>}
        <Button size="sm" variant="ghost" icon={<Copy className="size-3.5" />} onClick={() => navigator.clipboard.writeText(m.content).then(() => toast('Copied'))}>Copy</Button>
        {r?.status === 'failed' && <Link to={`/agents/${r.agent_id}?run=${r.id}`} className="inline-flex h-8 items-center gap-1.5 rounded-md px-2.5 text-[12.5px] text-ink-2 hover:bg-sunken hover:text-ink"><RotateCcw className="size-3.5" />Review and revise retry</Link>}
      </div>
      {open && r && <RunTrace run={r} />}
      {remember && <RememberDialog convId={convId} message={m} onClose={() => setRemember(false)} />}
    </div>
  )
}

function RunTrace({ run }: { run: any }) {
  const ctx = run.context ?? {}
  return (
    <div className="mt-2 space-y-3 rounded-lg border border-line bg-sunken/50 p-4 text-[12.5px]">
      {ctx.routing && <div>
        <div className="mb-1.5 font-medium text-ink">Model route</div>
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone={ctx.routing.class === 'hard' ? 'red' : ctx.routing.class === 'easy' ? 'green' : 'blue'}>{ctx.routing.class}</Badge>
          <Badge>{ctx.routing.selected_by}</Badge>
          <span className="text-muted" title="Heuristic confidence, not a measured probability">{Math.round(ctx.routing.confidence * 100)}% heuristic confidence</span>
        </div>
        <p className="mt-1 text-muted">{ctx.routing.reason}</p>
      </div>}
      <div>
        <div className="mb-1.5 font-medium text-ink">Context used</div>
        {!ctx.hits?.length && !ctx.preferences?.length && <div className="text-muted">No stored knowledge matched.</div>}
        <ul className="space-y-1">
          {ctx.preferences?.map((p: any) => <li key={`p${p.id}`}><Badge tone="violet">preference</Badge> <Link className="hover:text-accent" to={hrefFor('memory', p.id)!}>{p.title}</Link></li>)}
          {ctx.hits?.map((h: any) => (
            <li key={`${h.ref_type}${h.ref_id}`} className="flex items-center gap-2">
              <Badge>{h.ref_type}</Badge>
              <Link className="truncate hover:text-accent" to={hrefFor(h.ref_type, h.ref_id) ?? '#'}>{h.title}</Link>
              <span className="ml-auto shrink-0 text-muted">score {h.score}</span>
            </li>
          ))}
        </ul>
        {ctx.withheld > 0 && <div className="mt-1.5 text-amber">{ctx.withheld} item(s) withheld by permissions or privacy settings.</div>}
        {ctx.external_provider && ctx.excluded_privacy?.length > 0 && <div className="mt-1 text-muted">Sensitive memories excluded: external provider.</div>}
      </div>
      {ctx.graph?.length > 0 && (
        <div><div className="mb-1 font-medium text-ink">Graph connections</div>
          <ul className="space-y-0.5 font-mono text-[11.5px] text-ink-2">{ctx.graph.slice(0, 8).map((g: string) => <li key={g}>{g}</li>)}</ul></div>
      )}
      <div>
        <div className="mb-1 font-medium text-ink">Steps</div>
        <ol className="space-y-1.5">
          {(run.steps ?? []).filter((s: any) => s.type !== 'context').map((s: any, i: number) => (
            <li key={i} className="flex gap-2">
              <span className="w-4 shrink-0 text-muted">{i + 1}</span>
              {s.type === 'tool' ? <span><Wrench className="mr-1 inline size-3 text-accent" /><span className="font-medium">{s.name}</span> <span className="text-muted">→ {String(s.result).slice(0, 180)}</span></span>
                : <span>{s.tool_calls?.length ? `Model requested ${s.tool_calls.map((t: any) => t.name).join(', ')}` : 'Model answered'}</span>}
            </li>
          ))}
        </ol>
      </div>
      <Link to={`/agents/${run.agent_id}?run=${run.id}`} className="inline-block text-accent hover:underline">Open full run #{run.id}</Link>
    </div>
  )
}

function LiveRun({ runId, onCancel }: { runId: number; onCancel: () => void }) {
  const run = useQuery({ queryKey: ['run', runId], queryFn: () => api.get(`/agents/runs/${runId}`), refetchInterval: 1500 })
  const steps = run.data?.steps ?? []
  const last = steps[steps.length - 1]
  return (
    <div className="rounded-lg border border-line bg-surface p-4">
      <div className="flex items-center gap-2 text-[13px]">
        <Loader2 className="size-4 animate-spin text-accent" />
        <span className="font-medium">{run.data?.agent_name ?? 'Agent'}</span>
        <span className="text-muted" role="status">{progressText(last)} <Elapsed /></span>
        <Button size="sm" variant="ghost" className="ml-auto" icon={<Square className="size-3" />} onClick={onCancel}>Stop</Button>
      </div>
      {run.data?.children?.map((ch: any) => (
        <div key={ch.id} className="ml-6 mt-2 flex items-center gap-2 text-[12.5px] text-muted">↳ delegated to <span className="text-ink">{ch.agent_name}</span><StatusBadge status={ch.status} /></div>
      ))}
    </div>
  )
}

function RememberDialog({ convId, message, onClose }: { convId: number; message: any; onClose: () => void }) {
  const [title, setTitle] = useState(message.content.split('\n')[0].replace(/[#*-]/g, '').trim().slice(0, 120))
  const [type, setType] = useState('knowledge')
  const toast = useToast()
  const qc = useQueryClient()
  const save = useMutation({
    mutationFn: () => api.post(`/ai/conversations/${convId}/remember`, { message_id: message.id, title, type }),
    onSuccess: () => { toast('Saved to memory'); qc.invalidateQueries({ queryKey: ['memories'] }); onClose() },
    onError: (e: Error) => toast(e.message, 'error'),
  })
  return (
    <Dialog open onClose={onClose} title="Save to durable memory"
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" loading={save.isPending} onClick={() => save.mutate()}>Save memory</Button></>}>
      <div className="space-y-4">
        <p className="text-[13px] text-muted">Conversations are working memory. Saving promotes this answer to durable memory, with the session recorded as its source.</p>
        <Field label="Title"><Input value={title} onChange={e => setTitle(e.target.value)} /></Field>
        <Field label="Type"><Select value={type} onChange={e => setType(e.target.value)}>
          {['knowledge', 'fact', 'research', 'lesson', 'preference', 'instruction', 'decision'].map(t => <option key={t}>{t}</option>)}
        </Select></Field>
        <div className="max-h-40 overflow-y-auto rounded-md bg-sunken p-3 text-[12.5px] text-ink-2">{message.content}</div>
      </div>
    </Dialog>
  )
}

function ContextPreview({ query, agentId, projectId, onClose }: { query: string; agentId: string; projectId?: number; onClose: () => void }) {
  const q = useQuery({ queryKey: ['preview', query, agentId, projectId], queryFn: () => api.post('/ai/context-preview', { query, agent_id: agentId ? +agentId : undefined, project_id: projectId }) })
  return (
    <Dialog open onClose={onClose} title="What the agent will see" wide>
      {q.isLoading ? <Loading /> : q.data && (
        <div className="space-y-3 text-[13px]">
          <div className="flex flex-wrap gap-2">
            {q.data.route.error ? <Badge tone="red">{q.data.route.error}</Badge> : <>
              <Badge tone={q.data.route.class === 'hard' ? 'red' : q.data.route.class === 'easy' ? 'green' : 'blue'}>{q.data.route.class}</Badge>
              <Badge tone="blue">{q.data.route.provider}</Badge><Badge>{q.data.route.model}</Badge>
              <Badge tone={q.data.route.local ? 'green' : 'amber'}>{q.data.route.local ? 'local — data stays on this machine' : 'external provider'}</Badge></>}
            {q.data.withheld > 0 && <Badge tone="amber">{q.data.withheld} withheld</Badge>}
          </div>
          {!q.data.route.error && <p className="text-[12px] text-muted" title="Heuristic confidence, not a measured probability">
            {q.data.route.reason} · {Math.round(q.data.route.confidence * 100)}% heuristic confidence · selected by {q.data.route.selected_by}
          </p>}
          <pre className="max-h-[50vh] overflow-auto whitespace-pre-wrap rounded-md bg-sunken p-4 font-mono text-[12px] leading-relaxed text-ink-2">{q.data.rendered}</pre>
        </div>
      )}
    </Dialog>
  )
}

const SEV: Record<string, string> = { high: 'border-bad/40 bg-bad-soft', medium: 'border-amber/35 bg-amber-soft', low: 'border-line bg-raised/60', info: 'border-accent/25 bg-accent-soft/60' }

function Insights() {
  const q = useQuery({ queryKey: ['insights'], queryFn: () => api.get('/intelligence/insights') })
  const state = useActionState()
  if (q.isLoading) return <Loading label="Analysing your knowledge" />
  if (q.isError) return <div className="mt-6"><EmptyState title="Insights unavailable">{(q.error as Error).message}</EmptyState></div>
  if (!q.data.length) return <div className="mt-8"><EmptyState icon={<Sparkles className="size-7" />} title="Nothing stands out">As projects, tasks and memories accumulate, NEXUS will surface risks, gaps, conflicts and connections here.</EmptyState></div>
  return (
    <div className="mt-8 grid gap-3 md:grid-cols-2">
      {q.data.map((i: any) => (
        <div key={i.key} className={cx('rounded-xl border p-4', SEV[i.severity])}>
          <div className="mb-1 flex items-center gap-2"><Badge tone={i.severity === 'high' ? 'red' : i.severity === 'medium' ? 'amber' : 'violet'}>{i.kind}</Badge><span className="min-w-0 flex-1 text-[14px] font-semibold">{i.title}</span>
            <button onClick={() => state.mutate({ key: i.key, state: 'snoozed', hours: 24 * 7, msg: 'Hidden for a week' })} className="text-[12px] text-muted hover:text-ink">Snooze</button>
            <button onClick={() => state.mutate({ key: i.key, state: 'dismissed', msg: 'Dismissed' })} className="text-[12px] text-muted hover:text-ink">Dismiss</button></div>
          <p className="text-[13px] text-ink-2">{i.detail}</p>
          <div className="mt-2 flex flex-wrap gap-1.5">{i.refs.map((r: any, k: number) => r.ref_id ? <Link key={k} to={hrefFor(r.ref_type, r.ref_id) ?? '#'}><Badge>{r.ref_type} · {String(r.title).slice(0, 36)}</Badge></Link> : <Badge key={k}>{r.title}</Badge>)}</div>
        </div>
      ))}
    </div>
  )
}

function Overview() {
  const q = useQuery({ queryKey: ['intel-overview'], queryFn: () => api.get('/intelligence/overview') })
  if (q.isLoading) return <div className="mt-6"><Loading /></div>
  if (q.isError || !q.data) return null
  const o = q.data
  const runs = o.agents.runs_week as Record<string, number>
  const HEALTH: Record<string, ['green' | 'amber' | 'red' | 'neutral', string]> = { on_track: ['green', 'on track'], at_risk: ['amber', 'at risk'],
    off_track: ['red', 'off track'], not_started: ['neutral', 'not started'], done: ['neutral', 'done'], archived: ['neutral', 'archived'] }
  const stats: [string, string | number, string, string][] = [
    ['Open tasks', o.tasks.open, `${o.tasks.overdue} overdue · ${o.tasks.due_week} due this week`, '/tasks'],
    ['Done this week', o.tasks.done_week, 'tasks completed', '/tasks'],
    ['Agent runs (7 days)', Object.values(runs).reduce((a, b) => a + b, 0), `${runs.completed ?? 0} completed · ${runs.failed ?? 0} failed`, '/agents'],
    ['Automations', o.workflows.enabled, `${o.workflows.runs_week} runs · ${o.workflows.failed_week} failed this week`, '/workflows'],
    ['Learned (7 days)', o.knowledge.learned_week, `${o.knowledge.relationships_week} new links · ${o.knowledge.proposed} to review`, '/memory'],
  ]
  return (
    <div className="mt-6 space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        {stats.map(([l, v, sub, to]) => (
          <Link key={l} to={to} className="panel block px-4 py-3 hover:border-line-strong">
            <div className="text-[12px] text-muted">{l}</div><div className="text-[22px] font-semibold">{v}</div><div className="truncate text-[11.5px] text-muted">{sub}</div>
          </Link>))}
      </div>
      {o.projects.length > 0 && (
        <div className="panel px-5 py-3">
          <div className="mb-1 text-[13px] font-semibold">Project health</div>
          <ul className="divide-y divide-line/70">
            {o.projects.map((p: any) => { const [tone, label] = HEALTH[p.health.status] ?? ['neutral', p.health.status]; return (
              <li key={p.id} className="flex flex-wrap items-center gap-3 py-2 text-[13px]">
                <Link to={`/projects/${p.id}`} className="w-48 truncate font-medium hover:underline">{p.name}</Link>
                <Badge tone={tone} dot>{label}</Badge>
                <span className="min-w-0 flex-1 truncate text-[12px] text-muted">{p.health.signals.filter((s: any) => !s.ok).map((s: any) => s.detail).join(' · ') || `${p.health.counts.done} of ${p.health.counts.tasks} tasks done`}</span>
                <span className="text-[12px] text-muted">{p.health.progress}%</span>
              </li>) })}
          </ul>
        </div>)}
    </div>
  )
}
