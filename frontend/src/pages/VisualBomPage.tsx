import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { API_BASE, apiFetch } from '../api/client'

import { PageShell } from '../components/PageShell'

type VisualLine = {
  id: string
  detection_id: string
  component_id: string | null
  quantity: number
  detection_class: string
  ocr_text: string | null
  ocr_confidence: number | null
  detection_confidence: number
  identification_confidence: number | null
  identification_status: string
  review_status: string
  manufacturer: string | null
  part_number: string | null
  bounding_box: { x1: number; y1: number; x2: number; y2: number } | null
  evidence: Record<string, unknown> | null
  bom_line_id: string | null
}

type VisualBom = {
  id: string
  pcb_analysis_id: string
  status: string
  summary: Record<string, number | string> | null
  bom_analysis_id: string | null
  transferred_at: string | null
  lines: VisualLine[]
}

export function VisualBomPage() {
  const { visualBomId } = useParams()
  const [bom, setBom] = useState<VisualBom | null>(null)
  const [selectedLineId, setSelectedLineId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [transferMsg, setTransferMsg] = useState<string | null>(null)

  const load = async (id: string) => {
    const response = await apiFetch(`${API_BASE}/api/v1/vision/visual-boms/${id}`)
    if (!response.ok) throw new Error('Visual BOM not found')
    const body = (await response.json()) as VisualBom
    setBom(body)
    setSelectedLineId(body.lines[0]?.id ?? null)
  }

  useEffect(() => {
    if (!visualBomId) return
    void load(visualBomId).catch((err: unknown) => setError(err instanceof Error ? err.message : 'Load failed'))
  }, [visualBomId])

  const selected = useMemo(
    () => bom?.lines.find((l) => l.id === selectedLineId) ?? null,
    [bom, selectedLineId],
  )

  const transfer = async () => {
    if (!bom) return
    setBusy(true)
    setError(null)
    setTransferMsg(null)
    try {
      const response = await apiFetch(`${API_BASE}/api/v1/vision/visual-boms/${bom.id}/transfer`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ board_name: 'From Visual BOM', only_confirmed: true, auto_analyze: true }),
      })
      if (!response.ok) throw new Error(await response.text())
      const body = await response.json()
      setTransferMsg(`Transferred → BOM ${body.bom_analysis_id} (${body.bom_lines_created} lines)`)
      await load(bom.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Transfer failed')
    } finally {
      setBusy(false)
    }
  }

  const identified = bom?.lines.filter((l) => l.identification_status === 'IDENTIFIED').length ?? 0
  const unidentified = bom?.lines.filter((l) => l.identification_status !== 'IDENTIFIED').length ?? 0

  return (
    <PageShell
      title="Visual BOM"
      description="Board-level inventory from detections. Quantity = distinct detection count. Materials only after Phase 3 transfer of confirmed components."
    >
      <p className="mb-4 text-sm">
        <Link to="/vision" className="text-[var(--brand-dark)] hover:underline">
          ← PCB Vision
        </Link>
        {bom && (
          <>
            {' · '}
            <Link to={`/vision`} className="text-[var(--brand-dark)] hover:underline">
              PCB analysis {bom.pcb_analysis_id.slice(0, 8)}…
            </Link>
          </>
        )}
      </p>

      {error && (
        <p className="mb-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      )}
      {transferMsg && (
        <p className="mb-4 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
          {transferMsg}{' '}
          {bom?.bom_analysis_id && (
            <Link className="underline" to={`/bom/${bom.bom_analysis_id}`}>
              Open Phase 3 BOM
            </Link>
          )}
        </p>
      )}

      {!bom && !error && <p className="text-sm text-[var(--muted)]">Loading…</p>}

      {bom && (
        <div className="space-y-6 text-sm">
          <div className="grid gap-3 sm:grid-cols-4">
            <Stat label="Status" value={bom.status} />
            <Stat label="Lines" value={String(bom.lines.length)} />
            <Stat label="Identified" value={String(identified)} />
            <Stat label="Unidentified" value={String(unidentified)} />
          </div>

          <pre className="overflow-auto rounded bg-slate-50 p-3 text-xs">{JSON.stringify(bom.summary, null, 2)}</pre>

          <button
            type="button"
            disabled={busy || Boolean(bom.bom_analysis_id)}
            onClick={() => void transfer()}
            className="rounded-md bg-[var(--brand)] px-4 py-2 text-white disabled:opacity-60"
          >
            {bom.bom_analysis_id ? 'Already transferred' : busy ? 'Transferring…' : 'Transfer confirmed → Phase 3'}
          </button>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className="overflow-auto rounded border border-[var(--line)]">
              <table className="min-w-full text-left text-xs">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="px-2 py-1">Class</th>
                    <th className="px-2 py-1">OCR</th>
                    <th className="px-2 py-1">Part</th>
                    <th className="px-2 py-1">Qty</th>
                    <th className="px-2 py-1">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {bom.lines.map((line) => (
                    <tr
                      key={line.id}
                      className={`cursor-pointer border-t border-[var(--line)] ${
                        selectedLineId === line.id ? 'bg-amber-50' : ''
                      }`}
                      onClick={() => setSelectedLineId(line.id)}
                    >
                      <td className="px-2 py-1">{line.detection_class}</td>
                      <td className="px-2 py-1">{line.ocr_text ?? '—'}</td>
                      <td className="px-2 py-1">
                        {line.manufacturer} {line.part_number}
                      </td>
                      <td className="px-2 py-1">{line.quantity}</td>
                      <td className="px-2 py-1">{line.identification_status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {selected && (
              <div className="rounded border border-[var(--line)] p-3">
                <h3 className="font-semibold">Line detail</h3>
                <p className="mt-2">Detection: {selected.detection_id}</p>
                <p>
                  Confidences — det {(selected.detection_confidence * 100).toFixed(0)}% · OCR{' '}
                  {selected.ocr_confidence != null ? `${(selected.ocr_confidence * 100).toFixed(0)}%` : '—'} · ID{' '}
                  {selected.identification_confidence ?? '—'}
                </p>
                <p>Review: {selected.review_status}</p>
                <p className="text-xs text-[var(--muted)]">Box: {JSON.stringify(selected.bounding_box)}</p>
                <pre className="mt-2 overflow-auto rounded bg-slate-50 p-2 text-xs">
                  {JSON.stringify(selected.evidence, null, 2)}
                </pre>
                {selected.component_id && (
                  <Link className="text-[var(--brand-dark)] hover:underline" to={`/components/${selected.component_id}`}>
                    Open component profile
                  </Link>
                )}
                <p className="mt-2 text-xs">
                  Locate on PCB: open vision analysis and select detection {selected.detection_id.slice(0, 8)}…
                </p>
              </div>
            )}
          </div>

          <details>
            <summary className="cursor-pointer font-medium">Export-ready JSON</summary>
            <pre className="mt-2 max-h-64 overflow-auto rounded bg-slate-50 p-3 text-xs">
              {JSON.stringify(bom, null, 2)}
            </pre>
          </details>
        </div>
      )}
    </PageShell>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-[var(--line)] p-3">
      <p className="text-xs uppercase tracking-wide text-[var(--muted)]">{label}</p>
      <p className="mt-1 text-lg font-semibold">{value}</p>
    </div>
  )
}
