import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import { API_BASE, apiFetch } from '../api/client'

import { PageShell } from '../components/PageShell'

type MaterialSummary = {
  id: string
  standardized_name: string
  chemical_symbol: string | null
  is_crm: boolean
  is_srm: boolean
  is_precious: boolean
  verification_statuses: string[]
}

type Stats = {
  materials: number
  crm: number
  srm: number
  precious: number
}

type Filter = 'all' | 'CRM' | 'SRM' | 'PRECIOUS'

export function KnowledgePage() {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const [items, setItems] = useState<MaterialSummary[]>([])
  const [total, setTotal] = useState(0)
  const [stats, setStats] = useState<Stats | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const endpoint = useMemo(() => {
    const params = new URLSearchParams({ limit: '100', offset: '0' })
    if (query.trim()) params.set('q', query.trim())
    if (filter !== 'all') params.set('classification', filter)
    return `${API_BASE}/api/v1/materials?${params.toString()}`
  }, [query, filter])

  useEffect(() => {
    void apiFetch(`${API_BASE}/api/v1/materials/statistics`)
      .then(async (response) => {
        if (!response.ok) throw new Error('Failed to load statistics')
        return response.json()
      })
      .then(setStats)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : 'Stats error'))
  }, [])

  useEffect(() => {
    setBusy(true)
    setError(null)
    void apiFetch(endpoint)
      .then(async (response) => {
        if (!response.ok) throw new Error(await response.text())
        return response.json()
      })
      .then((body) => {
        setItems(body.items)
        setTotal(body.total)
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : 'Search failed'))
      .finally(() => setBusy(false))
  }, [endpoint])

  const ensureImported = async () => {
    setBusy(true)
    setError(null)
    try {
      const response = await apiFetch(`${API_BASE}/api/v1/materials/import`, { method: 'POST' })
      if (!response.ok) throw new Error(await response.text())
      const statsResponse = await apiFetch(`${API_BASE}/api/v1/materials/statistics`)
      setStats(await statsResponse.json())
      const listResponse = await apiFetch(endpoint)
      const body = await listResponse.json()
      setItems(body.items)
      setTotal(body.total)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Import failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <PageShell
      title="Knowledge Base"
      description="Versioned CRM/SRM and precious-material reference from Regulation (EU) 2024/1252. Verified classifications are labelled explicitly."
    >
      <div className="space-y-6">
        {stats && (
          <div className="grid gap-3 sm:grid-cols-4">
            <Stat label="Materials" value={stats.materials} />
            <Stat label="CRM" value={stats.crm} />
            <Stat label="SRM" value={stats.srm} />
            <Stat label="Precious" value={stats.precious} />
          </div>
        )}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <label className="flex-1 text-sm">
            <span className="text-[var(--muted)]">Search name or symbol</span>
            <input
              className="mt-1 w-full rounded-md border border-[var(--line)] px-3 py-2"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="e.g. Cobalt, Li, PGM"
            />
          </label>
          <div className="flex flex-wrap gap-2">
            {(['all', 'CRM', 'SRM', 'PRECIOUS'] as Filter[]).map((value) => (
              <button
                key={value}
                type="button"
                onClick={() => setFilter(value)}
                className={[
                  'rounded-md px-3 py-2 text-sm',
                  filter === value
                    ? 'bg-[var(--brand)] text-white'
                    : 'border border-[var(--line)] text-[var(--ink)]',
                ].join(' ')}
              >
                {value}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => void ensureImported()}
            disabled={busy}
            className="rounded-md border border-[var(--line)] px-3 py-2 text-sm hover:bg-slate-50 disabled:opacity-60"
          >
            Import / refresh dataset
          </button>
        </div>

        {error && (
          <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </p>
        )}

        <p className="text-xs text-[var(--muted)]">
          {busy ? 'Loading…' : `${total} material(s)`}
        </p>

        <div className="overflow-hidden rounded-lg border border-[var(--line)]">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-[var(--muted)]">
              <tr>
                <th className="px-3 py-2">Material</th>
                <th className="px-3 py-2">Symbol</th>
                <th className="px-3 py-2">Flags</th>
                <th className="px-3 py-2">Verification</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} className="border-t border-[var(--line)]">
                  <td className="px-3 py-2">
                    <Link className="font-medium text-[var(--brand-dark)] hover:underline" to={`/knowledge/${item.id}`}>
                      {item.standardized_name}
                    </Link>
                  </td>
                  <td className="px-3 py-2 text-[var(--muted)]">{item.chemical_symbol ?? '—'}</td>
                  <td className="px-3 py-2">
                    <Flags item={item} />
                  </td>
                  <td className="px-3 py-2 text-xs text-[var(--muted)]">
                    {item.verification_statuses.join(', ') || '—'}
                  </td>
                </tr>
              ))}
              {!busy && items.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-3 py-6 text-[var(--muted)]">
                    No materials loaded. Use “Import / refresh dataset”.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </PageShell>
  )
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg border border-[var(--line)] p-3">
      <p className="text-xs uppercase tracking-wide text-[var(--muted)]">{label}</p>
      <p className="mt-1 text-xl font-semibold">{value}</p>
    </div>
  )
}

function Flags({ item }: { item: MaterialSummary }) {
  return (
    <div className="flex flex-wrap gap-1">
      {item.is_crm && <Badge tone="teal">CRM</Badge>}
      {item.is_srm && <Badge tone="blue">SRM</Badge>}
      {item.is_precious && <Badge tone="amber">Precious</Badge>}
      {!item.is_crm && !item.is_srm && !item.is_precious && <span className="text-[var(--muted)]">—</span>}
    </div>
  )
}

function Badge({ children, tone }: { children: string; tone: 'teal' | 'blue' | 'amber' }) {
  const styles = {
    teal: 'bg-teal-50 text-teal-800',
    blue: 'bg-sky-50 text-sky-800',
    amber: 'bg-amber-50 text-amber-800',
  }
  return <span className={`rounded px-1.5 py-0.5 text-xs font-medium ${styles[tone]}`}>{children}</span>
}
