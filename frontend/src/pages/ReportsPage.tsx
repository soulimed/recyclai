import { useEffect, useState } from 'react'

import { API_BASE, apiFetch } from '../api/client'

import { PageShell } from '../components/PageShell'

type BomItem = { id: string; analysis_status: string; board?: { name: string } | null }
type VisualItem = { id: string; status: string; pcb_analysis_id?: string }
type EstItem = {
  id: string
  methodology_version: string
  bom_analysis_id: string | null
  summary: Record<string, number> | null
}
type ReportRow = {
  id: string
  report_type: string
  format: string
  status: string
  title: string
  file_name: string | null
  file_size_bytes: number | null
  warnings: string[] | null
  generated_at: string | null
  created_at: string
}

const REPORT_TYPES = [
  { value: 'bom_analysis', label: 'BOM Analysis Report' },
  { value: 'visual_pcb', label: 'Visual PCB Analysis Report' },
  { value: 'material_inventory', label: 'Material Inventory Report' },
  { value: 'comprehensive', label: 'Comprehensive Product Report' },
] as const

export function ReportsPage() {
  const [boms, setBoms] = useState<BomItem[]>([])
  const [visuals, setVisuals] = useState<VisualItem[]>([])
  const [runs, setRuns] = useState<EstItem[]>([])
  const [history, setHistory] = useState<ReportRow[]>([])
  const [reportType, setReportType] = useState('comprehensive')
  const [format, setFormat] = useState<'xlsx' | 'pdf'>('xlsx')
  const [bomId, setBomId] = useState('')
  const [visualId, setVisualId] = useState('')
  const [runId, setRunId] = useState('')
  const [preview, setPreview] = useState<Record<string, unknown> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const loadSources = async () => {
    const [bomRes, visRes, estRes, histRes] = await Promise.all([
      apiFetch(`${API_BASE}/api/v1/bom`),
      apiFetch(`${API_BASE}/api/v1/vision/visual-boms`),
      apiFetch(`${API_BASE}/api/v1/estimation/runs`),
      apiFetch(`${API_BASE}/api/v1/reports`),
    ])
    if (bomRes.ok) setBoms((await bomRes.json()).items ?? [])
    if (visRes.ok) {
      const body = await visRes.json()
      setVisuals(body.items ?? body ?? [])
    }
    if (estRes.ok) setRuns((await estRes.json()).items ?? [])
    if (histRes.ok) setHistory((await histRes.json()).items ?? [])
  }

  useEffect(() => {
    void loadSources()
  }, [])

  const bodyPayload = () => ({
    report_type: reportType,
    bom_analysis_id: bomId || null,
    visual_bom_id: visualId || null,
    estimation_run_id: runId || null,
  })

  const doPreview = async () => {
    setBusy(true)
    setError(null)
    try {
      const response = await apiFetch(`${API_BASE}/api/v1/reports/preview`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(bodyPayload()),
      })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail ?? 'Preview failed')
      }
      setPreview(await response.json())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Preview failed')
    } finally {
      setBusy(false)
    }
  }

  const doGenerate = async () => {
    setBusy(true)
    setError(null)
    try {
      const response = await apiFetch(`${API_BASE}/api/v1/reports/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...bodyPayload(), format }),
      })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail ?? 'Generation failed')
      }
      const row = await response.json()
      setPreview(row.payload_snapshot ?? null)
      await loadSources()
      if (row.id) {
        window.open(`${API_BASE}/api/v1/reports/${row.id}/download`, '_blank')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Generation failed')
    } finally {
      setBusy(false)
    }
  }

  const warnings = (preview?.warnings as string[] | undefined) ?? []

  return (
    <PageShell
      title="Reports"
      description="Export BOM, Visual PCB, and material inventory analyses as professional XLSX or PDF. Missing quantities stay UNKNOWN — never implied as zero."
    >
      {error && (
        <p className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
          {error}
        </p>
      )}

      <div className="mb-6 grid gap-4 md:grid-cols-2">
        <label className="block text-sm">
          <span className="text-[var(--muted)]">Report type</span>
          <select
            className="mt-1 w-full rounded-md border border-[var(--line)] bg-white px-3 py-2"
            value={reportType}
            onChange={(e) => setReportType(e.target.value)}
          >
            {REPORT_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          <span className="text-[var(--muted)]">Format</span>
          <select
            className="mt-1 w-full rounded-md border border-[var(--line)] bg-white px-3 py-2"
            value={format}
            onChange={(e) => setFormat(e.target.value as 'xlsx' | 'pdf')}
          >
            <option value="xlsx">Excel (.xlsx)</option>
            <option value="pdf">PDF (.pdf)</option>
          </select>
        </label>
        <label className="block text-sm">
          <span className="text-[var(--muted)]">BOM analysis</span>
          <select
            className="mt-1 w-full rounded-md border border-[var(--line)] bg-white px-3 py-2"
            value={bomId}
            onChange={(e) => setBomId(e.target.value)}
          >
            <option value="">None</option>
            {boms.map((b) => (
              <option key={b.id} value={b.id}>
                {(b.board?.name ?? 'BOM') + ` (${b.analysis_status})`}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          <span className="text-[var(--muted)]">Visual BOM</span>
          <select
            className="mt-1 w-full rounded-md border border-[var(--line)] bg-white px-3 py-2"
            value={visualId}
            onChange={(e) => setVisualId(e.target.value)}
          >
            <option value="">None</option>
            {visuals.map((v) => (
              <option key={v.id} value={v.id}>
                {v.id.slice(0, 8)}… ({v.status})
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm md:col-span-2">
          <span className="text-[var(--muted)]">Material estimation run</span>
          <select
            className="mt-1 w-full rounded-md border border-[var(--line)] bg-white px-3 py-2"
            value={runId}
            onChange={(e) => setRunId(e.target.value)}
          >
            <option value="">None</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.id.slice(0, 8)}… — {r.methodology_version}
                {r.summary?.unique_materials != null
                  ? ` — ${r.summary.unique_materials} materials`
                  : ''}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="mb-6 flex flex-wrap gap-2">
        <button
          type="button"
          disabled={busy}
          onClick={() => void doPreview()}
          className="rounded-md border border-[var(--line)] px-4 py-2 text-sm disabled:opacity-50"
        >
          Preview
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => void doGenerate()}
          className="rounded-md bg-[var(--brand)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {busy ? 'Working…' : `Generate ${format.toUpperCase()}`}
        </button>
      </div>

      {warnings.length > 0 && (
        <div className="mb-6 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-950">
          <p className="font-medium">Incomplete data warnings</p>
          <ul className="mt-1 list-disc pl-5">
            {warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
          <p className="mt-2 text-xs">
            Blank or missing material masses are UNKNOWN — do not treat them as zero.
          </p>
        </div>
      )}

      {preview && (
        <div className="mb-8">
          <h3 className="mb-2 text-sm font-semibold">Preview snapshot</h3>
          <pre className="max-h-80 overflow-auto rounded-md border border-[var(--line)] bg-slate-50 p-3 text-xs">
            {JSON.stringify(
              {
                schema_version: preview.schema_version,
                report_type: preview.report_type,
                source_ids: preview.source_ids,
                executive_summary: preview.executive_summary,
                warnings: preview.warnings,
                sections_available: Object.fromEntries(
                  Object.entries(
                    (preview.sections as Record<string, { available?: boolean }>) || {},
                  ).map(([k, v]) => [k, v?.available ?? false]),
                ),
              },
              null,
              2,
            )}
          </pre>
        </div>
      )}

      <div>
        <h3 className="mb-2 text-sm font-semibold">Report history</h3>
        {history.length === 0 ? (
          <p className="text-sm text-[var(--muted)]">No generated reports yet.</p>
        ) : (
          <ul className="space-y-2 text-sm">
            {history.map((r) => (
              <li
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[var(--line)] px-3 py-2"
              >
                <div>
                  <p className="font-medium">
                    {r.title}{' '}
                    <span className="text-xs font-normal text-[var(--muted)]">
                      {r.report_type} · {r.format} · {r.status}
                    </span>
                  </p>
                  <p className="text-xs text-[var(--muted)]">
                    {r.generated_at ?? r.created_at}
                    {r.file_size_bytes != null ? ` · ${r.file_size_bytes} bytes` : ''}
                  </p>
                </div>
                {r.status === 'completed' && (
                  <a
                    className="text-[var(--brand-dark)] underline"
                    href={`${API_BASE}/api/v1/reports/${r.id}/download`}
                  >
                    Download {r.file_name ?? r.format}
                  </a>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </PageShell>
  )
}
