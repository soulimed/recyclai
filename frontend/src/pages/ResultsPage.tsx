import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { API_BASE, apiFetch } from '../api/client'
import { PageShell } from '../components/PageShell'

type BomItem = { id: string; analysis_status?: string; board?: { name?: string } | null }
type ReportItem = {
  id: string
  title: string
  report_type: string
  format: string
  status: string
  created_at?: string
}

export function ResultsPage() {
  const [boms, setBoms] = useState<BomItem[]>([])
  const [reports, setReports] = useState<ReportItem[]>([])
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(true)

  useEffect(() => {
    setBusy(true)
    Promise.all([
      apiFetch(`${API_BASE}/api/v1/bom`).then(async (r) => {
        if (!r.ok) throw new Error(await r.text())
        return r.json()
      }),
      apiFetch(`${API_BASE}/api/v1/reports`).then(async (r) => {
        if (!r.ok) throw new Error(await r.text())
        return r.json()
      }),
    ])
      .then(([bomBody, reportBody]) => {
        setBoms(bomBody.items ?? bomBody ?? [])
        setReports(reportBody.items ?? [])
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : 'Failed to load results'))
      .finally(() => setBusy(false))
  }, [])

  return (
    <PageShell
      title="Analysis Results"
      description="Board analyses and generated reports from existing APIs (no duplicated workflows)."
    >
      {error && <p className="mb-4 text-sm text-red-700">{error}</p>}
      {busy && <p className="text-sm text-[var(--muted)]">Loading…</p>}

      <section className="mt-4">
        <h2 className="text-lg font-medium">BOM analyses</h2>
        {boms.length === 0 && !busy ? (
          <p className="mt-2 text-sm text-[var(--muted)]">
            No BOM analyses yet. Start from <Link className="underline" to="/bom">BOM Analysis</Link>.
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-[var(--line)] rounded border border-[var(--line)]">
            {boms.slice(0, 25).map((b) => (
              <li key={b.id} className="flex items-center justify-between px-3 py-2 text-sm">
                <span>
                  {b.board?.name || 'Board'} · {b.analysis_status || 'unknown'}
                </span>
                <Link className="text-[var(--brand-dark)] underline" to={`/bom/${b.id}`}>
                  Open
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="mt-8">
        <h2 className="text-lg font-medium">Generated reports</h2>
        {reports.length === 0 && !busy ? (
          <p className="mt-2 text-sm text-[var(--muted)]">
            No reports yet. Generate from <Link className="underline" to="/reports">Reports</Link>.
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-[var(--line)] rounded border border-[var(--line)]">
            {reports.slice(0, 25).map((r) => (
              <li key={r.id} className="flex items-center justify-between px-3 py-2 text-sm">
                <span>
                  {r.title} · {r.report_type}/{r.format} · {r.status}
                </span>
                <a
                  className="text-[var(--brand-dark)] underline"
                  href={`${API_BASE}/api/v1/reports/${r.id}/download`}
                  onClick={(e) => {
                    e.preventDefault()
                    void apiFetch(`${API_BASE}/api/v1/reports/${r.id}/download`).then(async (resp) => {
                      if (!resp.ok) {
                        setError('Download failed — check permissions/session')
                        return
                      }
                      const blob = await resp.blob()
                      const url = URL.createObjectURL(blob)
                      const a = document.createElement('a')
                      a.href = url
                      a.download = `${r.title || 'report'}.${r.format || 'bin'}`
                      a.click()
                      URL.revokeObjectURL(url)
                    })
                  }}
                >
                  Download
                </a>
              </li>
            ))}
          </ul>
        )}
      </section>
    </PageShell>
  )
}
