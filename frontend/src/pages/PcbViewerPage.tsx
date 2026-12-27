import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { API_BASE, apiFetch } from '../api/client'
import { PageShell } from '../components/PageShell'

type VisionItem = {
  id: string
  mode?: string
  processing_status?: string
  detection_count?: number
  original_filename?: string | null
}

export function PcbViewerPage() {
  const [items, setItems] = useState<VisionItem[]>([])
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(true)

  useEffect(() => {
    setBusy(true)
    apiFetch(`${API_BASE}/api/v1/vision/analyses`)
      .then(async (r) => {
        if (!r.ok) throw new Error(await r.text())
        return r.json()
      })
      .then((body) => setItems(body.items ?? body ?? []))
      .catch((err: unknown) => setError(err instanceof Error ? err.message : 'Failed to load vision analyses'))
      .finally(() => setBusy(false))
  }, [])

  const openDetail = async (id: string) => {
    setError(null)
    const r = await apiFetch(`${API_BASE}/api/v1/vision/analyses/${id}`)
    if (!r.ok) {
      setError(await r.text())
      return
    }
    setSelected(await r.json())
  }

  return (
    <PageShell
      title="PCB Detection Viewer"
      description="Browse existing vision analyses and detections via the Phase 4 API. Full overlay editing remains on PCB Vision."
    >
      {error && <p className="mb-4 text-sm text-red-700">{error}</p>}
      <p className="text-sm text-[var(--muted)]">
        For upload, association and Visual BOM, use <Link className="underline" to="/vision">PCB Vision</Link>.
      </p>
      {busy && <p className="mt-4 text-sm text-[var(--muted)]">Loading…</p>}
      <ul className="mt-4 divide-y divide-[var(--line)] rounded border border-[var(--line)]">
        {items.length === 0 && !busy && (
          <li className="px-3 py-4 text-sm text-[var(--muted)]">No vision analyses yet.</li>
        )}
        {items.map((item) => (
          <li key={item.id} className="flex items-center justify-between px-3 py-2 text-sm">
            <span>
              {item.original_filename || item.id} · mode={item.mode || '?'} · status=
              {item.processing_status || '?'} · detections={item.detection_count ?? '—'}
            </span>
            <button
              type="button"
              className="text-[var(--brand-dark)] underline"
              onClick={() => void openDetail(item.id)}
            >
              Inspect
            </button>
          </li>
        ))}
      </ul>
      {selected && (
        <pre className="mt-6 max-h-96 overflow-auto rounded border border-[var(--line)] bg-slate-50 p-3 text-xs">
          {JSON.stringify(selected, null, 2)}
        </pre>
      )}
    </PageShell>
  )
}
