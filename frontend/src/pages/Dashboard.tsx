import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { API_BASE, fetchHealth } from '../api/client'

import { PageShell } from '../components/PageShell'

export function Dashboard() {
  const [apiStatus, setApiStatus] = useState<'checking' | 'ok' | 'down'>('checking')

  useEffect(() => {
    fetchHealth()
      .then(() => setApiStatus('ok'))
      .catch(() => setApiStatus('down'))
  }, [])

  return (
    <PageShell
      title="Dashboard"
      description="Academic platform overview for WEEE/DEEE critical materials analysis. Phase 0 foundation is online."
    >
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-[var(--line)] p-4">
          <p className="text-xs uppercase tracking-wide text-[var(--muted)]">API</p>
          <p className="mt-2 text-lg font-medium">
            {apiStatus === 'checking' && 'Checking…'}
            {apiStatus === 'ok' && 'Healthy'}
            {apiStatus === 'down' && 'Unavailable'}
          </p>
          <p className="mt-1 text-xs text-[var(--muted)]">{API_BASE}</p>
        </div>
        <div className="rounded-lg border border-[var(--line)] p-4">
          <p className="text-xs uppercase tracking-wide text-[var(--muted)]">Phase</p>
          <p className="mt-2 text-lg font-medium">0 — Foundation</p>
        </div>
        <div className="rounded-lg border border-[var(--line)] p-4">
          <p className="text-xs uppercase tracking-wide text-[var(--muted)]">Objectives</p>
          <p className="mt-2 text-lg font-medium">O1–O5 pending</p>
        </div>
      </div>
      <div className="mt-6 flex flex-wrap gap-3">
        <Link
          to="/analysis/new"
          className="rounded-md bg-[var(--brand)] px-4 py-2 text-sm font-medium text-white hover:bg-[var(--brand-dark)]"
        >
          Start analysis
        </Link>
        <Link
          to="/settings"
          className="rounded-md border border-[var(--line)] px-4 py-2 text-sm font-medium text-[var(--ink)] hover:bg-slate-50"
        >
          Settings
        </Link>
      </div>
    </PageShell>
  )
}
