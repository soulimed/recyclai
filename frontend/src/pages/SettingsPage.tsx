import { useEffect, useState } from 'react'

import { API_BASE, apiFetch, fetchHealth } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { PageShell } from '../components/PageShell'

export function SettingsPage() {
  const { user, logout } = useAuth()
  const [health, setHealth] = useState<Record<string, unknown> | null>(null)
  const [modules, setModules] = useState<Record<string, unknown> | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([
      fetchHealth().then((h) => setHealth(h as unknown as Record<string, unknown>)),
      apiFetch(`${API_BASE}/api/v1/modules`).then(async (r) => {
        if (!r.ok) throw new Error(await r.text())
        return r.json()
      }),
    ])
      .then(([, mods]) => setModules(mods))
      .catch((err: unknown) => setError(err instanceof Error ? err.message : 'Failed to load settings'))
  }, [])

  return (
    <PageShell
      title="Settings"
      description="Read-only environment and session information from existing health/module APIs."
    >
      {error && <p className="mb-4 text-sm text-red-700">{error}</p>}

      <section className="space-y-2 text-sm">
        <h2 className="text-lg font-medium">Session</h2>
        <p>
          Signed in as <strong>{user?.email}</strong> · role <strong>{user?.role}</strong>
        </p>
        <button type="button" className="underline text-[var(--brand-dark)]" onClick={() => void logout()}>
          Sign out
        </button>
      </section>

      <section className="mt-8 space-y-2 text-sm">
        <h2 className="text-lg font-medium">API</h2>
        <p className="text-[var(--muted)]">Base URL: {API_BASE}</p>
        <pre className="overflow-auto rounded border border-[var(--line)] bg-slate-50 p-3 text-xs">
          {JSON.stringify(health, null, 2)}
        </pre>
      </section>

      <section className="mt-8 space-y-2 text-sm">
        <h2 className="text-lg font-medium">Modules</h2>
        <pre className="max-h-80 overflow-auto rounded border border-[var(--line)] bg-slate-50 p-3 text-xs">
          {JSON.stringify(modules, null, 2)}
        </pre>
        <p className="text-xs text-[var(--muted)]">
          LLM provider keys and Docker secrets are configured via environment variables — not editable in the UI.
        </p>
      </section>
    </PageShell>
  )
}
