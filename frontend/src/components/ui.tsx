import { Fragment, createContext, useCallback, useContext, useEffect, useRef, useState, type ButtonHTMLAttributes, type InputHTMLAttributes,
  type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'
import { AlertTriangle, Check, Loader2, X } from 'lucide-react'

export const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ')

/* ---------- Buttons ---------- */
type BtnVariant = 'primary' | 'secondary' | 'ghost' | 'danger'
const BTN: Record<BtnVariant, string> = {
  primary: 'bg-gradient-to-b from-[#9d71fa] to-[#7c3aed] text-white border border-[#a78bfa]/40 shadow-[0_6px_20px_-8px_rgba(139,92,246,0.7)] hover:from-[#a982fb] hover:to-[#8b5cf6]',
  secondary: 'bg-raised text-ink border border-line hover:border-line-strong hover:bg-sunken',
  ghost: 'text-ink-2 hover:bg-sunken hover:text-ink border border-transparent',
  danger: 'bg-raised text-bad border border-bad/30 hover:bg-bad-soft',
}
export function Button({ variant = 'secondary', size = 'md', loading, icon, children, className, ...p }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: BtnVariant; size?: 'sm' | 'md'; loading?: boolean; icon?: ReactNode }) {
  return (
    <button {...p} disabled={p.disabled || loading}
      className={cx('inline-flex items-center justify-center gap-1.5 rounded-md font-medium transition-colors duration-150',
        'disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap',
        size === 'sm' ? 'h-7 px-2.5 text-[12.5px]' : 'h-9 px-3.5 text-[13px]', BTN[variant], className)}>
      {loading ? <Loader2 className="size-3.5 animate-spin" /> : icon}
      {children}
    </button>
  )
}

export function IconButton({ label, children, className, ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return (
    <button {...p} aria-label={label} title={label}
      className={cx('inline-flex size-8 items-center justify-center rounded-md text-muted hover:bg-sunken hover:text-ink transition-colors', className)}>
      {children}
    </button>
  )
}

/* ---------- Form controls ---------- */
const FIELD = 'rounded-md border border-line bg-raised px-3 text-[13.5px] text-ink placeholder:text-muted/70 ' +
  'transition-colors focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/25 disabled:opacity-60'
// Full width unless the caller sets its own width class.
const width = (c?: string) => (/(^|\s)w-/.test(c ?? '') ? '' : 'w-full')
export const Input = ({ className, ...p }: InputHTMLAttributes<HTMLInputElement>) =>
  <input {...p} className={cx(FIELD, width(className), 'h-9', className)} />
export const Textarea = ({ className, ...p }: TextareaHTMLAttributes<HTMLTextAreaElement>) =>
  <textarea {...p} className={cx(FIELD, width(className), 'py-2 leading-relaxed', className)} />
export const Select = ({ className, children, ...p }: SelectHTMLAttributes<HTMLSelectElement>) =>
  <select {...p} className={cx(FIELD, width(className), 'h-9 pr-8 appearance-none bg-[url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%2712%27 height=%2712%27 viewBox=%270 0 24 24%27 fill=%27none%27 stroke=%27%238583a3%27 stroke-width=%272%27%3E%3Cpath d=%27m6 9 6 6 6-6%27/%3E%3C/svg%3E")] bg-[right_10px_center] bg-no-repeat', className)}>{children}</select>

export function Field({ label, hint, error, children, className }: { label: string; hint?: ReactNode; error?: string; children: ReactNode; className?: string }) {
  return (
    <label className={cx('block', className)}>
      <span className="mb-1.5 block text-[12.5px] font-medium text-ink-2">{label}</span>
      {children}
      {hint && !error && <span className="mt-1 block text-[12px] text-muted">{hint}</span>}
      {error && <span className="mt-1 block text-[12px] text-bad">{error}</span>}
    </label>
  )
}

export function Toggle({ checked, onChange, label, hint }: { checked: boolean; onChange: (v: boolean) => void; label: string; hint?: string }) {
  return (
    <label className="flex cursor-pointer items-start gap-3 py-1">
      <button type="button" role="switch" aria-checked={checked} onClick={() => onChange(!checked)}
        className={cx('mt-0.5 h-5 w-9 shrink-0 rounded-full border transition-colors', checked ? 'border-accent bg-accent' : 'border-line-strong bg-raised')}>
        <span className={cx('block size-3.5 rounded-full bg-white shadow transition-transform', checked ? 'translate-x-[18px]' : 'translate-x-[2px]')} />
      </button>
      <span>
        <span className="block text-[13.5px] text-ink">{label}</span>
        {hint && <span className="block text-[12px] text-muted">{hint}</span>}
      </span>
    </label>
  )
}

export function TagInput({ value, onChange, placeholder }: { value: string[]; onChange: (v: string[]) => void; placeholder?: string }) {
  const [draft, setDraft] = useState('')
  const add = () => { const t = draft.trim(); if (t && !value.includes(t)) onChange([...value, t]); setDraft('') }
  return (
    <div className={cx(FIELD, 'w-full flex min-h-9 flex-wrap items-center gap-1.5 py-1.5')}>
      {value.map(t => (
        <span key={t} className="inline-flex items-center gap-1 rounded bg-sunken px-1.5 py-0.5 text-[12px] text-ink-2">
          {t}<button type="button" aria-label={`Remove ${t}`} onClick={() => onChange(value.filter(x => x !== t))}><X className="size-3" /></button>
        </span>
      ))}
      <input value={draft} onChange={e => setDraft(e.target.value)} placeholder={value.length ? '' : placeholder}
        onKeyDown={e => { if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); add() } else if (e.key === 'Backspace' && !draft) onChange(value.slice(0, -1)) }}
        onBlur={add} className="min-w-20 flex-1 bg-transparent text-[13px] outline-none" />
    </div>
  )
}

/** Progressive disclosure for forms: creating asks only the essentials; the rest is one click away. */
export function MoreOptions({ open, onToggle, what, className }: { open: boolean; onToggle: () => void; what: string; className?: string }) {
  return (
    <button type="button" onClick={onToggle} aria-expanded={open} className={cx('justify-self-start text-[12.5px] text-accent-ink hover:underline', className)}>
      {open ? 'Fewer options' : `More options (${what})`}
    </button>
  )
}

/* ---------- Surfaces ---------- */
export function Card({ children, className, pad = true }: { children: ReactNode; className?: string; pad?: boolean }) {
  return <div className={cx('panel', pad && 'p-5', className)}>{children}</div>
}

export function SectionTitle({ children, action, className }: { children: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div className={cx('mb-3 flex items-baseline justify-between gap-3', className)}>
      <h2 className="text-[15px] font-semibold">{children}</h2>
      {action}
    </div>
  )
}

export function PageHeader({ title, eyebrow, description, actions }: { title: string; eyebrow?: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-7 flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5">
      <div className="min-w-0">
        {eyebrow && <div className="mb-1.5 text-[11.5px] font-medium uppercase tracking-[0.12em] text-accent-ink">{eyebrow}</div>}
        <h1 className="text-[32px] leading-tight">{title}</h1>
        {description && <p className="mt-1.5 max-w-2xl text-[13.5px] text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  )
}

/* ---------- Badges ---------- */
const TONES = {
  neutral: 'bg-white/[0.04] text-ink-2 border-line', cyan: 'bg-[#22d3ee1a] text-cyan border-cyan/25', violet: 'bg-accent-soft text-accent-ink border-accent/20',
  green: 'bg-ok-soft text-ok border-ok/20', red: 'bg-bad-soft text-bad border-bad/20',
  amber: 'bg-amber-soft text-amber border-amber/25', blue: 'bg-info-soft text-info border-info/20',
}
export type Tone = keyof typeof TONES
export function Badge({ tone = 'neutral', children, className, dot }: { tone?: Tone; children: ReactNode; className?: string; dot?: boolean }) {
  return (
    <span className={cx('inline-flex items-center gap-1 rounded border px-1.5 py-px text-[11.5px] font-medium leading-5', TONES[tone], className)}>
      {dot && <span className="size-1.5 rounded-full bg-current" />}{children}
    </span>
  )
}

const STATUS_TONE: Record<string, Tone> = {
  active: 'green', connected: 'green', completed: 'green', done: 'green', ready: 'green', approved: 'green', ok: 'green',
  running: 'blue', in_progress: 'blue', queued: 'blue', processing: 'blue', planning: 'blue',
  proposed: 'violet', needs_review: 'amber', pending: 'amber', waiting_approval: 'amber', blocked: 'amber', paused: 'amber',
  unverified: 'amber', untested: 'amber', todo: 'neutral', backlog: 'neutral', archived: 'neutral', skipped: 'neutral', disconnected: 'neutral',
  failed: 'red', error: 'red', rejected: 'red', cancelled: 'neutral', denied: 'red', pending_approval: 'amber',
}
export const StatusBadge = ({ status }: { status: string }) =>
  <Badge tone={STATUS_TONE[status] ?? 'neutral'} dot>{STATUS_LABEL[status] ?? status.replace(/_/g, ' ')}</Badge>

const STATUS_LABEL: Record<string, string> = { done: 'completed', todo: 'to do', needs_review: 'needs review', waiting_approval: 'needs approval', pending_approval: 'needs approval' }
const PRIORITY_TONE: Record<string, Tone> = { critical: 'red', urgent: 'red', high: 'amber', medium: 'neutral', low: 'blue' }
export const PriorityBadge = ({ priority }: { priority: string }) => <Badge tone={PRIORITY_TONE[priority] ?? 'neutral'}>{priority}</Badge>

/* ---------- States ---------- */
export function Loading({ label = 'Loading', className }: { label?: string; className?: string }) {
  return <div className={cx('flex items-center gap-2 py-10 text-[13px] text-muted', className)}><Loader2 className="size-4 animate-spin text-accent" />{label}…</div>
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx('animate-pulse rounded bg-sunken', className)} />
}

export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  return (
    <div className="flex items-start gap-3 rounded-lg border border-bad/25 bg-bad-soft/50 p-4 text-[13px]">
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-bad" />
      <div className="flex-1">
        <div className="font-medium text-bad">Something went wrong</div>
        <div className="text-ink-2">{error instanceof Error ? error.message : String(error)}</div>
      </div>
      {retry && <Button size="sm" onClick={retry}>Retry</Button>}
    </div>
  )
}

export function EmptyState({ icon, title, children, action }: { icon?: ReactNode; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center rounded-lg border border-dashed border-line-strong/70 px-6 py-12 text-center">
      {icon && <div className="mb-3 text-accent/70">{icon}</div>}
      <div className="text-[16px] font-semibold text-ink">{title}</div>
      {children && <p className="mt-1 max-w-md text-[13px] text-muted">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

/* ---------- Dialog & Drawer ---------- */
function useEscape(onClose: () => void) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [onClose])
}

export function Dialog({ open, onClose, title, children, footer, wide }: { open: boolean; onClose: () => void; title: string; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  useEscape(onClose)
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/60 p-4 pt-[8vh] backdrop-blur-sm animate-fade-in" onMouseDown={onClose}>
      <div role="dialog" aria-modal aria-label={title} onMouseDown={e => e.stopPropagation()}
        className={cx('w-full rounded-xl border border-line bg-surface shadow-[var(--shadow-float)] animate-rise', wide ? 'max-w-3xl' : 'max-w-lg')}>
        <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
          <h2 className="text-[16px] font-semibold">{title}</h2>
          <IconButton label="Close" onClick={onClose}><X className="size-4" /></IconButton>
        </div>
        <div className="max-h-[70vh] overflow-y-auto px-5 py-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-line bg-canvas/60 px-5 py-3">{footer}</div>}
      </div>
    </div>
  )
}

export function Drawer({ open, onClose, title, children, actions }: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; actions?: ReactNode }) {
  useEscape(onClose)
  if (!open) return null
  return (
    <div className="fixed inset-0 z-40 bg-black/50 backdrop-blur-[2px] animate-fade-in" onMouseDown={onClose}>
      <aside onMouseDown={e => e.stopPropagation()} role="dialog" aria-modal
        className="absolute inset-y-0 right-0 flex w-full max-w-xl flex-col border-l border-line bg-surface shadow-[var(--shadow-float)] animate-rise">
        <div className="flex items-start justify-between gap-3 border-b border-line px-6 py-4">
          <div className="min-w-0 flex-1">{typeof title === 'string' ? <h2 className="text-[19px] font-semibold leading-snug">{title}</h2> : title}</div>
          <div className="flex items-center gap-1">{actions}<IconButton label="Close" onClick={onClose}><X className="size-4" /></IconButton></div>
        </div>
        <div className="flex-1 overflow-y-auto px-6 py-5">{children}</div>
      </aside>
    </div>
  )
}

export function Confirm({ open, onClose, onConfirm, title, children, confirmLabel = 'Delete', loading }:
  { open: boolean; onClose: () => void; onConfirm: () => void; title: string; children: ReactNode; confirmLabel?: string; loading?: boolean }) {
  return (
    <Dialog open={open} onClose={onClose} title={title}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="danger" loading={loading} onClick={onConfirm}>{confirmLabel}</Button></>}>
      <div className="text-[13.5px] text-ink-2">{children}</div>
    </Dialog>
  )
}

/* ---------- Tabs ---------- */
export function Tabs<T extends string>({ tabs, value, onChange }: { tabs: { id: T; label: string; count?: number }[]; value: T; onChange: (t: T) => void }) {
  return (
    <div role="tablist" className="mb-5 flex gap-5 overflow-x-auto border-b border-line [scrollbar-width:none]">
      {tabs.map(t => (
        <button key={t.id} role="tab" aria-selected={value === t.id} onClick={() => onChange(t.id)}
          className={cx('-mb-px shrink-0 whitespace-nowrap border-b-2 pb-2.5 text-[13.5px] transition-colors', value === t.id ? 'border-accent font-medium text-ink' : 'border-transparent text-muted hover:text-ink')}>
          {t.label}{t.count !== undefined && <span className="ml-1.5 text-[12px] text-muted">{t.count}</span>}
        </button>
      ))}
    </div>
  )
}

export function Progress({ value }: { value: number }) {
  return <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/[0.06]"><div className="h-full rounded-full bg-gradient-to-r from-[#7c3aed] to-[#c084fc] transition-all" style={{ width: `${Math.min(100, value)}%` }} /></div>
}

/* ---------- Toasts ---------- */
type Toast = { id: number; tone: 'ok' | 'error'; text: string }
const ToastCtx = createContext<(text: string, tone?: 'ok' | 'error') => void>(() => {})
export const useToast = () => useContext(ToastCtx)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])
  const id = useRef(0)
  const push = useCallback((text: string, tone: 'ok' | 'error' = 'ok') => {
    const t = { id: ++id.current, tone, text }
    setToasts(x => [...x, t])
    setTimeout(() => setToasts(x => x.filter(y => y.id !== t.id)), tone === 'error' ? 6000 : 3200)
  }, [])
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="pointer-events-none fixed bottom-5 right-5 z-[60] flex flex-col gap-2" aria-live="polite">
        {toasts.map(t => (
          <div key={t.id} className="pointer-events-auto flex max-w-sm items-start gap-2.5 rounded-md border border-line bg-surface px-3.5 py-2.5 text-[13px] shadow-[var(--shadow-float)] animate-rise">
            {t.tone === 'ok' ? <Check className="mt-0.5 size-4 text-ok" /> : <AlertTriangle className="mt-0.5 size-4 text-bad" />}
            <span className="text-ink-2">{t.text}</span>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  )
}

/* ---------- Key/value ---------- */
export function Meta({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[110px_1fr] gap-x-4 gap-y-2 text-[13px]">
      {items.map(([k, v]) => <Fragment key={k}><dt className="text-muted">{k}</dt><dd className="min-w-0 text-ink-2">{v ?? '—'}</dd></Fragment>)}
    </dl>
  )
}
