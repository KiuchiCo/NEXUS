import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { Button, Field, Input } from '../components/ui'

export default function Login({ onAuthed }: { onAuthed: (token: string) => void }) {
  const status = useQuery({ queryKey: ['auth-status'], queryFn: () => api.get('/auth/status') })
  const setup = status.data?.needs_setup
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const r = await api.post(setup ? '/auth/setup' : '/auth/login', { username, password })
      onAuthed(r.token)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed')
    } finally { setBusy(false) }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <section className="relative hidden overflow-hidden border-r border-line bg-[#08080f] lg:block">
        <svg className="absolute inset-0 h-full w-full opacity-[0.55]" aria-hidden>
          {Array.from({ length: 22 }).map((_, i) => {
            const x = 60 + ((i * 137) % 520), y = 80 + ((i * 89) % 620)
            const x2 = 60 + (((i + 5) * 137) % 520), y2 = 80 + (((i + 5) * 89) % 620)
            return <g key={i}><line x1={x} y1={y} x2={x2} y2={y2} stroke="#2a2a48" strokeWidth="1" /><circle cx={x} cy={y} r={i % 4 ? 3 : 5} fill={i % 4 ? '#4b4b7a' : '#8b5cf6'} /></g>
          })}
        </svg>
        <div className="relative flex h-full flex-col justify-end p-14">
          <div className="max-w-md">
            <div className="mb-4 font-semibold text-[15px] tracking-[0.2em] text-accent">J.A.R.V.I.S.</div>
            <h1 className="font-serif text-[44px] leading-[1.08]">Tell it once.<br /><em className="text-ink-2">It remembers.</em></h1>
            <p className="mt-5 text-[15px] leading-relaxed text-ink-2">
              Your personal AI assistant, powered by the NEXUS Intelligence Core. Save facts, decisions, documents and projects, then ask J.A.R.V.I.S. about them in plain English. Every answer shows where it came from.
            </p>
          </div>
        </div>
      </section>
      <section className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm">
          <h2 className="font-serif text-[28px]">{setup ? 'Set up J.A.R.V.I.S.' : 'Welcome back'}</h2>
          <p className="mb-7 mt-1 text-[13.5px] text-muted">
            {setup ? 'Set up the owner account. It protects your memory, agents and stored credentials.' : 'Sign in to your intelligence workspace.'}
          </p>
          <div className="space-y-4">
            <Field label="Username"><Input autoFocus autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} required minLength={2} /></Field>
            <Field label="Password" hint={setup ? 'At least 8 characters.' : undefined}>
              <Input type="password" autoComplete={setup ? 'new-password' : 'current-password'} value={password} onChange={e => setPassword(e.target.value)} required minLength={8} />
            </Field>
            {error && <div className="rounded-md bg-bad-soft px-3 py-2 text-[13px] text-bad">{error}</div>}
            <Button type="submit" variant="primary" loading={busy || status.isLoading} className="w-full">{setup ? 'Create account' : 'Sign in'}</Button>
          </div>
        </form>
      </section>
    </div>
  )
}
