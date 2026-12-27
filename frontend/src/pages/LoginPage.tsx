import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext'

export function LoginPage() {
  const { user, login, bootstrap } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [mode, setMode] = useState<'login' | 'bootstrap'>('login')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/" replace />

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      if (mode === 'bootstrap') await bootstrap(email, password, fullName || undefined)
      else await login(email, password)
      navigate('/', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6">
      <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[var(--brand)]">PDS-007</p>
      <h1 className="mt-2 text-3xl font-semibold text-[var(--ink)]">RECYCLAI sign in</h1>
      <p className="mt-2 text-sm text-[var(--muted)]">
        Shared deployment requires authentication. First install uses bootstrap to create the ADMIN.
      </p>
      <form onSubmit={onSubmit} className="mt-8 space-y-4 rounded-lg border border-[var(--line)] bg-[var(--panel)] p-6">
        <label className="block text-sm">
          <span className="text-[var(--muted)]">Email</span>
          <input
            className="mt-1 w-full rounded border border-[var(--line)] px-3 py-2"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </label>
        {mode === 'bootstrap' && (
          <label className="block text-sm">
            <span className="text-[var(--muted)]">Full name</span>
            <input
              className="mt-1 w-full rounded border border-[var(--line)] px-3 py-2"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
            />
          </label>
        )}
        <label className="block text-sm">
          <span className="text-[var(--muted)]">Password</span>
          <input
            className="mt-1 w-full rounded border border-[var(--line)] px-3 py-2"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={10}
          />
        </label>
        {error && <p className="text-sm text-red-700">{error}</p>}
        <button
          type="submit"
          disabled={busy}
          className="w-full rounded bg-[var(--brand)] px-3 py-2 text-sm font-medium text-white disabled:opacity-60"
        >
          {busy ? 'Please wait…' : mode === 'bootstrap' ? 'Create admin' : 'Sign in'}
        </button>
        <button
          type="button"
          className="w-full text-sm text-[var(--muted)] underline"
          onClick={() => setMode(mode === 'login' ? 'bootstrap' : 'login')}
        >
          {mode === 'login' ? 'First-time bootstrap' : 'Back to sign in'}
        </button>
      </form>
    </div>
  )
}
