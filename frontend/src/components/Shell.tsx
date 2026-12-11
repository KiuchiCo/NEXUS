import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, Bell, Bot, BookMarked, Brain, CheckSquare, FileText, FolderKanban, Gavel, Home, LogOut, Menu, Network,
  Plug, Plus, Search, Settings, Sparkles, Workflow, Gauge, X } from 'lucide-react'
import { api } from '../lib/api'
import { useRealtime } from '../lib/realtime'
import { ago, hrefFor } from '../lib/format'
import { cx, IconButton } from './ui'

// Everyday work first; AI internals and system pages last (progressive disclosure).
const NAV: { group: string; items: { to: string; label: string; icon: typeof Home }[] }[] = [
  { group: 'Workspace', items: [
    { to: '/', label: 'Command Centre', icon: Home }, { to: '/intelligence', label: 'Intelligence', icon: Sparkles },
    { to: '/projects', label: 'Projects', icon: FolderKanban }, { to: '/tasks', label: 'Tasks', icon: CheckSquare },
  ] },
  { group: 'Knowledge', items: [
    { to: '/memory', label: 'Memory Centre', icon: Brain }, { to: '/documents', label: 'Documents', icon: FileText },
    { to: '/decisions', label: 'Decisions', icon: Gavel }, { to: '/graph', label: 'Knowledge graph', icon: Network },
  ] },
  { group: 'AI', items: [{ to: '/agents', label: 'Agent HQ', icon: Bot }, { to: '/agent-network', label: 'Agent Network', icon: Network }, { to: '/workflows', label: 'Automations', icon: Workflow }] },
  { group: 'System', items: [
    { to: '/operations', label: 'Live Operations', icon: Activity }, { to: '/system-intelligence', label: 'System Intelligence', icon: Gauge },
    { to: '/activity', label: 'Audit trail', icon: BookMarked }, { to: '/connections', label: 'Connections', icon: Plug },
    { to: '/settings', label: 'Settings', icon: Settings },
  ] },
]

export function Logo({ className = 'h-7 w-8' }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 32" className={className} aria-hidden>
      <defs><linearGradient id="nx" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#60a5fa" /><stop offset=".5" stopColor="#8b5cf6" /><stop offset="1" stopColor="#c084fc" /></linearGradient></defs>
      <path d="M3 29 L14 3 L26 26 L37 3" stroke="url(#nx)" strokeWidth="5.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export default function Shell({ children, user, onLogout }: { children: ReactNode; user: { username: string }; onLogout: () => void }) {
  const live = useRealtime()
  const [palette, setPalette] = useState(false)
  const [mobileNav, setMobileNav] = useState(false)
  const drawer = useRef<HTMLDialogElement>(null)
  const loc = useLocation()
  const inChat = /^\/intelligence\/\d+/.test(loc.pathname)  // a conversation uses the full height, like a messaging app
  useEffect(() => setMobileNav(false), [loc.pathname])
  useEffect(() => {
    const dialog = drawer.current
    if (mobileNav && !dialog?.open) dialog?.showModal()
    if (!mobileNav && dialog?.open) dialog.close()
  }, [mobileNav])
  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 1024px)')
    const close = () => { if (desktop.matches) setMobileNav(false) }
    desktop.addEventListener('change', close)
    return () => desktop.removeEventListener('change', close)
  }, [])
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setPalette(p => !p) } }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [])
  const status = useQuery({ queryKey: ['dashboard', 'status'], queryFn: () => api.get('/system/status'), refetchInterval: 30000 })
  const s = status.data
  const healthy = !!s && s.database.ok && s.embeddings.ok === true && s.providers.some((p: any) => p.status === 'connected')

  const sidebar = (
    <nav aria-label="Workspace navigation" className="relative flex min-h-full flex-col overflow-hidden">
      <Link to="/" className="flex items-center gap-3 px-6 pb-7 pt-6">
        <Logo />
        <span><span className="block text-[22px] font-semibold leading-none tracking-[0.04em]">J.A.R.V.I.S.</span>
          <span className="mt-1 block text-[11.5px] text-muted">Powered by NEXUS Intelligence Core</span></span>
      </Link>
      <div className="relative z-10 flex-1 space-y-5 px-3">
        {NAV.map(g => (
          <div key={g.group}>
            {g.group && <div className="mb-1.5 px-3 text-[10.5px] font-medium uppercase tracking-[0.14em] text-muted">{g.group}</div>}
            {g.items.map(it => (
              <NavLink key={it.to} to={it.to} end={it.to === '/'}
                className={({ isActive }) => cx('group relative mb-0.5 flex items-center gap-3 rounded-lg px-3 py-2 text-[14px] transition-all duration-150',
                  isActive ? 'bg-gradient-to-r from-[#f59e0b]/20 to-[#f59e0b]/5 font-medium text-[#ffddab] shadow-[inset_0_0_0_1px_rgba(245,158,11,0.34)]'
                    : 'text-ink-2 hover:bg-white/[0.04] hover:text-ink')}>
                {({ isActive }) => <><it.icon className={cx('size-[17px]', isActive ? 'text-white' : 'text-muted group-hover:text-ink-2')} strokeWidth={1.7} />{it.label}</>}
              </NavLink>
            ))}
          </div>
        ))}
      </div>
      <div aria-hidden className="pointer-events-none absolute -bottom-40 -left-24 size-80 rounded-full border-t border-[#a78bfa]/40 bg-[radial-gradient(circle_at_50%_0%,rgba(139,92,246,0.35),rgba(30,27,75,0.4)_45%,transparent_70%)]" />
      <div className="relative z-10 space-y-2.5 px-3 pb-4 pt-3">
        <Link to="/settings?tab=system" className="block rounded-xl border border-line bg-surface/80 px-4 py-3 backdrop-blur transition-colors hover:border-line-strong">
          <div className="flex items-center gap-2.5 text-[14px] font-medium">
            <span className={cx('size-2.5 rounded-full', !s ? 'bg-muted' : healthy ? 'bg-ok shadow-[0_0_10px_#34d399]' : 'bg-amber shadow-[0_0_10px_#f5a524]')} />
            Updates {live ? 'connected' : 'reconnecting'}
          </div>
          <div className="mt-0.5 pl-5 text-[12px] text-muted">{status.isError ? 'Health check unavailable' : !s ? 'Checking systems…' : healthy ? 'Core checks passed' : 'Check system status'}</div>
        </Link>
        <UserMenu user={user} onLogout={onLogout} />
      </div>
    </nav>
  )

  return (
    <div className="flex min-h-screen">
      <a href="#main-content" className="sr-only z-50 rounded-md bg-raised p-3 focus:not-sr-only focus:fixed focus:left-3 focus:top-3">Skip to main content</a>
      {/* The whole sidebar scrolls on short windows, so the footer never covers menu items. */}
      <aside className="sticky top-0 hidden h-screen w-[256px] shrink-0 overflow-y-auto border-r border-line bg-[#08080f]/90 lg:block">{sidebar}</aside>
      <dialog ref={drawer} aria-label="Workspace menu" onCancel={() => setMobileNav(false)}
        onClick={e => { if (e.target === e.currentTarget) setMobileNav(false) }}
        className="fixed inset-0 m-0 h-[100dvh] max-h-none w-[min(320px,90vw)] max-w-none overflow-y-auto border-r border-line bg-[#08080f] text-ink backdrop:bg-black/60 lg:hidden">
        {mobileNav && <>
          <div className="flex justify-end px-3 pt-[max(0.5rem,env(safe-area-inset-top))]">
            <IconButton label="Close menu" onClick={() => setMobileNav(false)}><X className="size-5" /></IconButton>
          </div>
          {sidebar}
        </>}
      </dialog>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex min-h-16 items-center gap-3 px-4 pt-[env(safe-area-inset-top)] backdrop-blur-md md:px-8">
          <button onClick={() => setPalette(true)}
            className="mx-auto flex h-10 w-full min-w-0 max-w-[640px] items-center gap-3 rounded-xl border border-line bg-surface/80 px-4 text-[13.5px] text-muted transition-colors hover:border-line-strong">
            <Search className="size-4 shrink-0" /><span className="min-w-0 flex-1 truncate text-left">Search memories, projects, documents, or ask J.A.R.V.I.S.…</span>
            <kbd className="hidden rounded-md border border-line bg-raised px-1.5 py-0.5 text-[11px] text-ink-2 sm:inline">⌘ K</kbd>
          </button>
          <div className="flex items-center gap-2">
            <Notifications />
            <Link to="/settings" aria-label="Account" className="hidden size-9 items-center justify-center rounded-full border border-line bg-raised text-[13px] font-medium text-ink hover:border-line-strong sm:flex">{user.username[0]?.toUpperCase()}</Link>
          </div>
        </header>
        <Offline live={live} />
        <main id="main-content" tabIndex={-1} className={cx('mx-auto w-full max-w-[1480px] flex-1 px-4 pt-4 md:px-6 lg:pb-10', inChat ? 'pb-10' : 'pb-[calc(5.5rem+env(safe-area-inset-bottom))]')}>{children}</main>
      </div>
      {!inChat && <TabBar onMore={() => setMobileNav(true)} />}
      {palette && <Palette onClose={() => setPalette(false)} />}
    </div>
  )
}

// Phones and tablets: the five places people go most, one thumb away. Everything else is under "More".
const TABS = [{ to: '/', label: 'Home', icon: Home }, { to: '/intelligence', label: 'Intelligence', icon: Sparkles },
  { to: '/tasks', label: 'Tasks', icon: CheckSquare }, { to: '/memory', label: 'Memory', icon: Brain }]

function TabBar({ onMore }: { onMore: () => void }) {
  const loc = useLocation()
  const inMore = !TABS.some(t => t.to === '/' ? loc.pathname === '/' : loc.pathname.startsWith(t.to))
  const cls = (on: boolean) => cx('flex min-h-14 flex-col items-center justify-center gap-0.5 text-[10.5px] font-medium', on ? 'text-white' : 'text-muted')
  return (
    <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-line bg-[#08080f]/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-md lg:hidden">
      {TABS.map(t => (
        <NavLink key={t.to} to={t.to} end={t.to === '/'} className={({ isActive }) => cls(isActive)}>
          {({ isActive }) => <><t.icon className={cx('size-5', isActive && 'text-[#c4b5fd]')} strokeWidth={1.8} />{t.label}</>}
        </NavLink>))}
      <button onClick={onMore} className={cls(inMore)} aria-label="More sections"><Menu className={cx('size-5', inMore && 'text-[#c4b5fd]')} strokeWidth={1.8} />More</button>
    </nav>
  )
}

/** Says plainly when NEXUS cannot be reached, instead of letting requests fail silently. */
function Offline({ live }: { live: boolean }) {
  const [online, setOnline] = useState(navigator.onLine)
  const [grace, setGrace] = useState(true)  // the socket needs a moment to connect after start-up
  useEffect(() => {
    const on = () => setOnline(true), off = () => setOnline(false)
    window.addEventListener('online', on); window.addEventListener('offline', off)
    const t = setTimeout(() => setGrace(false), 6000)
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off); clearTimeout(t) }
  }, [])
  if (online && (live || grace)) return null
  return (
    <div role="status" className="mx-4 mt-2 flex flex-wrap items-center gap-2 rounded-lg border border-amber/40 bg-amber-soft px-3 py-2 text-[12.5px] text-ink-2 md:mx-8">
      <span className="min-w-0 flex-1">{online ? 'Reconnecting to NEXUS… You are seeing the last loaded data; live updates resume when the connection is back.'
        : 'No internet connection. You are seeing the last loaded data. Changes cannot be saved until you are back online.'}</span>
      <button onClick={() => location.reload()} className="rounded-md border border-line px-2 py-1 text-[12px] hover:bg-sunken">Retry</button>
    </div>
  )
}

function UserMenu({ user, onLogout }: { user: { username: string }; onLogout: () => void }) {
  const [open, setOpen] = useState(false)
  const nav = useNavigate()
  return (
    <div className="relative">
      {open && <>
        <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
        <div className="absolute bottom-14 left-0 right-0 z-50 rounded-lg border border-line bg-raised p-1 shadow-[var(--shadow-float)] animate-rise">
          <button onClick={() => { setOpen(false); nav('/settings?tab=security') }} className="flex w-full items-center gap-2 rounded px-3 py-2 text-[13px] text-ink-2 hover:bg-sunken hover:text-ink"><Settings className="size-4" />Account &amp; security</button>
          <button onClick={onLogout} className="flex w-full items-center gap-2 rounded px-3 py-2 text-[13px] text-ink-2 hover:bg-sunken hover:text-ink"><LogOut className="size-4" />Sign out</button>
        </div>
      </>}
      <button onClick={() => setOpen(o => !o)} className="flex w-full items-center gap-2.5 rounded-lg px-2 py-1.5 text-left hover:bg-white/[0.04]">
        <span className="flex size-8 items-center justify-center rounded-full bg-gradient-to-br from-[#7c3aed] to-[#3b82f6] text-[13px] font-semibold text-white">{user.username[0]?.toUpperCase()}</span>
        <span className="min-w-0 flex-1"><span className="block truncate text-[13px] font-medium">{user.username}</span><span className="block text-[11.5px] text-muted">Owner</span></span>
      </button>
    </div>
  )
}

export function NewMenu() {
  const [open, setOpen] = useState(false)
  const nav = useNavigate()
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const h = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', h)
    return () => document.removeEventListener('mousedown', h)
  }, [])
  const items: [string, string, typeof Home][] = [
    ['Ask JARVIS', '/intelligence', Sparkles], ['Remember something', '/memory?new=1', Brain], ['New task', '/tasks?new=1', CheckSquare],
    ['Record decision', '/decisions?new=1', Gavel], ['Upload document', '/documents?new=1', FileText], ['New project', '/projects?new=1', FolderKanban],
    ['New automation', '/workflows?new=1', Workflow],
  ]
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen(o => !o)}
        className="inline-flex h-11 items-center gap-2 rounded-xl border border-[#a78bfa]/40 bg-gradient-to-b from-[#9d71fa] to-[#7c3aed] px-5 text-[14px] font-medium text-white shadow-[0_8px_30px_-8px_rgba(139,92,246,0.8)] transition-transform hover:-translate-y-px">
        <Plus className="size-4" />New
      </button>
      {open && (
        <div className="absolute right-0 top-12 z-50 w-56 rounded-xl border border-line bg-raised p-1 shadow-[var(--shadow-float)] animate-rise">
          {items.map(([label, to, Icon]) => (
            <button key={label} onClick={() => { setOpen(false); nav(to) }}
              className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-[13px] text-ink-2 hover:bg-sunken hover:text-ink">
              <Icon className="size-4 text-accent-ink" />{label}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function Notifications() {
  const [open, setOpen] = useState(false)
  const qc = useQueryClient()
  const nav = useNavigate()
  const q = useQuery({ queryKey: ['notifications'], queryFn: () => api.get('/notifications'), refetchInterval: 60000 })
  const readAll = useMutation({ mutationFn: () => api.post('/notifications/read-all'), onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }) })
  const unread = q.data?.unread ?? 0
  const go = (n: any) => {
    setOpen(false)
    api.post(`/notifications/${n.id}/read`).then(() => qc.invalidateQueries({ queryKey: ['notifications'] }))
    const m = n.link?.match(/^\/(\w+)s\/(\d+)$/)
    nav(m ? (m[1] === 'approval' ? '/' : hrefFor(m[1], +m[2]) ?? '/') : n.link ?? '/')
  }
  return (
    <div className="relative">
      <IconButton label={`Notifications${unread ? ` (${unread} unread)` : ''}`} className="relative size-9" onClick={() => setOpen(o => !o)}>
        <Bell className="size-[18px]" />
        {unread > 0 && <span className="absolute right-1.5 top-1.5 size-2 rounded-full bg-[#c084fc] shadow-[0_0_8px_#c084fc]" />}
      </IconButton>
      {open && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
          <div className="absolute right-0 top-11 z-50 w-96 rounded-xl border border-line bg-raised shadow-[var(--shadow-float)] animate-rise">
            <div className="flex items-center justify-between border-b border-line px-4 py-3">
              <span className="text-[14px] font-semibold">Notifications {unread > 0 && <span className="ml-1 text-[12px] font-normal text-muted">{unread} unread</span>}</span>
              <span className="flex gap-3">
                {unread > 0 && <button className="text-[12px] text-accent-ink hover:underline" onClick={() => readAll.mutate()}>Mark all read</button>}
                <button className="text-[12px] text-muted hover:text-ink" onClick={() => { setOpen(false); nav('/settings?tab=notifications') }}>Settings</button>
              </span>
            </div>
            <div className="max-h-[420px] overflow-y-auto">
              {!q.data?.items.length && <div className="px-4 py-10 text-center text-[13px] text-muted">Nothing needs your attention.</div>}
              {q.data?.items.map((n: any) => (
                <button key={n.id} onClick={() => go(n)}
                  className={cx('flex w-full gap-3 border-b border-line/60 px-4 py-3 text-left last:border-0 hover:bg-sunken', !n.read && 'bg-accent-soft/50')}>
                  <span className={cx('mt-1.5 size-2 shrink-0 rounded-full', n.read ? 'bg-transparent' : n.level === 'error' ? 'bg-bad' : n.level === 'warn' ? 'bg-amber' : 'bg-accent')} />
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center justify-between gap-2 text-[13px] font-medium text-ink">{n.title}<span className="shrink-0 text-[11px] font-normal text-muted">{ago(n.created_at)}</span></span>
                    <span className="line-clamp-2 text-[12.5px] text-muted">{n.body}</span>
                  </span>
                </button>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  )
}

function Palette({ onClose }: { onClose: () => void }) {
  const [q, setQ] = useState('')
  const [sel, setSel] = useState(0)
  const nav = useNavigate()
  const s = useQuery({ queryKey: ['suggest', q], queryFn: () => api.get('/search/suggest', { q }), enabled: q.trim().length > 0 })
  const ents = useQuery({ queryKey: ['graph', 'search', q], queryFn: () => api.get('/graph/search', { q, limit: 5 }), enabled: q.trim().length > 1 })
  const pages = NAV.flatMap(g => g.items).filter(i => i.label.toLowerCase().includes(q.toLowerCase()))
  const results: { label: string; sub: string; to: string; icon: typeof Home }[] = [
    ...(q.trim() ? [{ label: `Ask JARVIS: “${q}”`, sub: 'Agents answer from your memory', to: `/intelligence?ask=${encodeURIComponent(q)}`, icon: Sparkles },
      { label: `Search everything for “${q}”`, sub: 'Semantic + full-text', to: `/search?q=${encodeURIComponent(q)}`, icon: Search }] : []),
    ...(s.data ?? []).map((r: any) => ({ label: r.title, sub: r.ref_type, to: hrefFor(r.ref_type, r.ref_id) ?? '/', icon: BookMarked })),
    ...(ents.data ?? []).filter((n: any) => !n.ref_type).map((n: any) => ({ label: n.label, sub: `graph · ${n.kind}`, to: `/graph?focus=${n.id}`, icon: Network })),
    ...pages.map(p => ({ label: p.label, sub: 'Go to page', to: p.to, icon: p.icon })),
  ]
  const go = (to: string) => { onClose(); nav(to) }
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 p-4 pt-[12vh] backdrop-blur-sm animate-fade-in" onMouseDown={onClose}>
      <div className="w-full max-w-2xl overflow-hidden rounded-xl border border-line bg-raised shadow-[var(--shadow-float)] animate-rise" onMouseDown={e => e.stopPropagation()}>
        <div className="flex items-center gap-3 border-b border-line px-4">
          <Search className="size-4 text-muted" />
          <input autoFocus value={q} onChange={e => { setQ(e.target.value); setSel(0) }} placeholder="Search memories, projects, agents, tasks, graph entities…"
            onKeyDown={e => {
              if (e.key === 'ArrowDown') { e.preventDefault(); setSel(x => Math.min(results.length - 1, x + 1)) }
              if (e.key === 'ArrowUp') { e.preventDefault(); setSel(x => Math.max(0, x - 1)) }
              if (e.key === 'Enter' && results[sel]) go(results[sel].to)
              if (e.key === 'Escape') onClose()
            }}
            className="h-14 flex-1 bg-transparent text-[15px] outline-none placeholder:text-muted" />
          <IconButton label="Close" onClick={onClose}><X className="size-4" /></IconButton>
        </div>
        <div className="max-h-[52vh] overflow-y-auto p-1.5">
          {results.map((r, i) => (
            <button key={`${r.to}-${i}`} onMouseEnter={() => setSel(i)} onClick={() => go(r.to)}
              className={cx('flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left', i === sel ? 'bg-accent-soft' : '')}>
              <r.icon className={cx('size-4 shrink-0', i === sel ? 'text-accent-ink' : 'text-muted')} />
              <span className="flex-1 truncate text-[13.5px] text-ink">{r.label}</span>
              <span className="text-[11.5px] text-muted">{r.sub}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
