import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { API_BASE, apiFetch } from '../api/client'

import { PageShell } from '../components/PageShell'

type BomLine = {
  id: string
  row_number: number
  original_part_number: string | null
  manufacturer: string | null
  quantity_value: number | null
  identification_status: string
  validation_status: string
  error_message: string | null
  component_id: string | null
  candidate_ids: string[] | null
}

type BomDetail = {
  id: string
  analysis_status: string
  total_rows: number
  valid_rows: number
  invalid_rows: number
  identified_components: number
  unidentified_components: number
  board?: { name: string } | null
  column_mapping?: Record<string, string | null> | null
  validation_report?: Record<string, unknown> | null
  summary_snapshot?: {
    component_summary?: Record<string, number>
    material_summary?: Record<string, number>
  } | null
  materials_snapshot?: {
    materials?: {
      material_name: string
      chemical_symbol: string | null
      crm: boolean | null
      srm: boolean | null
      precious: boolean | null
      total_component_instances: number
      unknown_quantity: boolean
      unknown_reasons: string[]
      declared_mass: { values: { unit: string; total: number }[] }
      estimated_mass: { values: { unit: string; total: number }[] }
      verification_status: string[]
    }[]
  } | null
  lines: BomLine[]
}

type MappingState = {
  part_number: string
  manufacturer: string
  quantity: string
  description: string
  reference_designators: string
}

const emptyMapping: MappingState = {
  part_number: '',
  manufacturer: '',
  quantity: '',
  description: '',
  reference_designators: '',
}

export function BomAnalysisPage() {
  const { analysisId: routeId } = useParams()
  const [step, setStep] = useState(1)
  const [file, setFile] = useState<File | null>(null)
  const [boardName, setBoardName] = useState('Board analysis')
  const [mapping, setMapping] = useState<MappingState>(emptyMapping)
  const [analysis, setAnalysis] = useState<BomDetail | null>(null)
  const [list, setList] = useState<{ id: string; analysis_status: string; board?: { name: string } }[]>([])
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [notes, setNotes] = useState('')

  const loadList = async () => {
    const response = await apiFetch(`${API_BASE}/api/v1/bom`)
    if (!response.ok) return
    const body = await response.json()
    setList(body.items ?? [])
  }

  const loadAnalysis = async (id: string) => {
    const response = await apiFetch(`${API_BASE}/api/v1/bom/${id}`)
    if (!response.ok) throw new Error('Failed to load BOM analysis')
    const body = (await response.json()) as BomDetail
    setAnalysis(body)
    if (body.column_mapping) {
      setMapping({
        part_number: body.column_mapping.part_number ?? '',
        manufacturer: body.column_mapping.manufacturer ?? '',
        quantity: body.column_mapping.quantity ?? '',
        description: body.column_mapping.description ?? '',
        reference_designators: body.column_mapping.reference_designators ?? '',
      })
    }
    if (body.summary_snapshot) setStep(5)
    else if (body.validation_report) setStep(3)
  }

  useEffect(() => {
    void loadList()
    if (routeId) void loadAnalysis(routeId).catch((err: unknown) => setError(String(err)))
  }, [routeId])

  const importBom = async () => {
    if (!file) {
      setError('Choose a CSV or XLSX file')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const form = new FormData()
      form.append('file', file)
      form.append('board_name', boardName)
      form.append('auto_analyze', 'false')
      const cleaned = Object.fromEntries(
        Object.entries(mapping).map(([k, v]) => [k, v || null]),
      )
      if (Object.values(cleaned).some(Boolean)) {
        form.append('column_mapping', JSON.stringify(cleaned))
      }
      const response = await apiFetch(`${API_BASE}/api/v1/bom/import`, { method: 'POST', body: form })
      if (!response.ok) throw new Error(await response.text())
      const body = (await response.json()) as BomDetail
      setAnalysis(body)
      setStep(3)
      await loadList()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Import failed')
    } finally {
      setBusy(false)
    }
  }

  const runAnalyze = async () => {
    if (!analysis) return
    setBusy(true)
    setError(null)
    try {
      setStep(4)
      const response = await apiFetch(`${API_BASE}/api/v1/bom/${analysis.id}/analyze`, { method: 'POST' })
      if (!response.ok) throw new Error(await response.text())
      setAnalysis(await response.json())
      setStep(5)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analyze failed')
    } finally {
      setBusy(false)
    }
  }

  const resolveLine = async (line: BomLine, action: string) => {
    if (!analysis) return
    setBusy(true)
    try {
      const response = await apiFetch(`${API_BASE}/api/v1/bom/${analysis.id}/resolve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          line_id: line.id,
          action,
          component_id: line.candidate_ids?.[0] ?? null,
          notes: notes || null,
        }),
      })
      if (!response.ok) throw new Error(await response.text())
      await loadAnalysis(analysis.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Resolve failed')
    } finally {
      setBusy(false)
    }
  }

  const unresolved = useMemo(
    () =>
      analysis?.lines.filter((l) =>
        ['AMBIGUOUS', 'NOT_FOUND', 'INVALID', 'PENDING'].includes(l.identification_status),
      ) ?? [],
    [analysis],
  )

  const componentSummary = analysis?.summary_snapshot?.component_summary
  const materialSummary = analysis?.summary_snapshot?.material_summary

  return (
    <PageShell
      title="BOM Analysis"
      description="Import Excel/CSV BOMs, map columns, validate rows, resolve components, and inspect board-level CRM/SRM material inventory."
    >
      <div className="mb-4 flex flex-wrap gap-2 text-xs">
        {['Upload', 'Mapping', 'Validation', 'Progress', 'Results'].map((label, idx) => (
          <button
            key={label}
            type="button"
            onClick={() => setStep(idx + 1)}
            className={`rounded-full border px-3 py-1 ${
              step === idx + 1 ? 'border-[var(--brand)] bg-[var(--brand)] text-white' : 'border-[var(--line)]'
            }`}
          >
            {idx + 1}. {label}
          </button>
        ))}
      </div>

      {error && (
        <p className="mb-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      )}

      {step === 1 && (
        <section className="space-y-3 text-sm">
          <label className="block">
            Board name
            <input
              className="mt-1 w-full rounded-md border border-[var(--line)] px-3 py-2"
              value={boardName}
              onChange={(e) => setBoardName(e.target.value)}
            />
          </label>
          <label className="block">
            BOM file (.csv / .xlsx)
            <input
              className="mt-1 block w-full text-sm"
              type="file"
              accept=".csv,.xlsx"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </label>
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              setStep(2)
            }}
            className="rounded-md bg-[var(--brand)] px-4 py-2 text-white"
          >
            Continue to column mapping
          </button>
          {list.length > 0 && (
            <div className="pt-4">
              <h3 className="font-semibold">Recent analyses</h3>
              <ul className="mt-2 space-y-1">
                {list.map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      className="text-[var(--brand-dark)] hover:underline"
                      onClick={() => void loadAnalysis(item.id).then(() => setStep(5))}
                    >
                      {item.board?.name ?? item.id} — {item.analysis_status}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      {step === 2 && (
        <section className="space-y-3 text-sm">
          <p className="text-[var(--muted)]">
            Optional: override auto-detected column names. Leave blank to use automatic detection.
          </p>
          {(Object.keys(emptyMapping) as (keyof MappingState)[]).map((key) => (
            <label key={key} className="block">
              {key}
              <input
                className="mt-1 w-full rounded-md border border-[var(--line)] px-3 py-2"
                value={mapping[key]}
                onChange={(e) => setMapping((prev) => ({ ...prev, [key]: e.target.value }))}
                placeholder="header name in file"
              />
            </label>
          ))}
          <button
            type="button"
            disabled={busy || !file}
            onClick={() => void importBom()}
            className="rounded-md bg-[var(--brand)] px-4 py-2 text-white disabled:opacity-60"
          >
            {busy ? 'Importing…' : 'Import BOM'}
          </button>
        </section>
      )}

      {step === 3 && analysis && (
        <section className="space-y-3 text-sm">
          <h3 className="font-semibold">Import validation</h3>
          <p>
            Total {analysis.total_rows} · Valid {analysis.valid_rows} · Invalid {analysis.invalid_rows}
          </p>
          <pre className="overflow-auto rounded bg-slate-50 p-3 text-xs">
            {JSON.stringify(analysis.validation_report, null, 2)}
          </pre>
          <button
            type="button"
            disabled={busy}
            onClick={() => void runAnalyze()}
            className="rounded-md bg-[var(--brand)] px-4 py-2 text-white"
          >
            Run component resolution
          </button>
        </section>
      )}

      {step === 4 && (
        <section className="text-sm text-[var(--muted)]">
          {busy ? 'Resolving components and aggregating materials…' : 'Analysis step ready.'}
        </section>
      )}

      {step >= 5 && analysis && (
        <section className="space-y-6 text-sm">
          <div className="grid gap-3 sm:grid-cols-4">
            <Stat label="Status" value={analysis.analysis_status} />
            <Stat label="Identified" value={String(analysis.identified_components)} />
            <Stat label="Unresolved" value={String(analysis.unidentified_components)} />
            <Stat label="CRM materials" value={String(materialSummary?.crm_materials ?? 0)} />
          </div>

          <div>
            <h3 className="font-semibold">Board summary</h3>
            <pre className="mt-2 overflow-auto rounded bg-slate-50 p-3 text-xs">
              {JSON.stringify({ componentSummary, materialSummary }, null, 2)}
            </pre>
          </div>

          <div>
            <h3 className="font-semibold">Component inventory</h3>
            <div className="mt-2 overflow-auto rounded border border-[var(--line)]">
              <table className="min-w-full text-left text-xs">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="px-2 py-1">Row</th>
                    <th className="px-2 py-1">Part</th>
                    <th className="px-2 py-1">Qty</th>
                    <th className="px-2 py-1">Status</th>
                    <th className="px-2 py-1">Link</th>
                  </tr>
                </thead>
                <tbody>
                  {analysis.lines.map((line) => (
                    <tr key={line.id} className="border-t border-[var(--line)]">
                      <td className="px-2 py-1">{line.row_number}</td>
                      <td className="px-2 py-1">
                        {line.manufacturer} {line.original_part_number}
                      </td>
                      <td className="px-2 py-1">{line.quantity_value ?? '—'}</td>
                      <td className="px-2 py-1">{line.identification_status}</td>
                      <td className="px-2 py-1">
                        {line.component_id ? (
                          <Link className="text-[var(--brand-dark)] hover:underline" to={`/components/${line.component_id}`}>
                            Component
                          </Link>
                        ) : (
                          '—'
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div>
            <h3 className="font-semibold">Material inventory</h3>
            <div className="mt-2 space-y-2">
              {(analysis.materials_snapshot?.materials ?? []).map((m) => (
                <div key={`${m.material_name}-${m.chemical_symbol}`} className="rounded border border-[var(--line)] p-3">
                  <p className="font-medium">
                    {m.material_name} {m.chemical_symbol ? `(${m.chemical_symbol})` : ''}
                  </p>
                  <p className="text-xs text-[var(--muted)]">
                    CRM={String(m.crm)} · SRM={String(m.srm)} · Precious={String(m.precious)} · instances=
                    {m.total_component_instances}
                  </p>
                  <p className="text-xs">
                    Declared: {m.declared_mass.values.map((v) => `${v.total} ${v.unit}`).join(', ') || '—'}
                  </p>
                  <p className="text-xs">
                    Estimated: {m.estimated_mass.values.map((v) => `${v.total} ${v.unit}`).join(', ') || '—'}
                  </p>
                  {m.unknown_quantity && (
                    <p className="text-xs text-amber-800">{m.unknown_reasons.join(' ')}</p>
                  )}
                  <p className="text-xs text-[var(--muted)]">Verification: {m.verification_status.join(', ')}</p>
                </div>
              ))}
              {(analysis.materials_snapshot?.materials ?? []).length === 0 && (
                <p className="text-[var(--muted)]">No aggregated materials yet.</p>
              )}
            </div>
          </div>

          <div>
            <h3 className="font-semibold">Unresolved components</h3>
            <textarea
              className="mt-2 w-full rounded-md border border-[var(--line)] px-3 py-2"
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Resolution notes"
            />
            <ul className="mt-2 space-y-2">
              {unresolved.map((line) => (
                <li key={line.id} className="rounded border border-[var(--line)] p-3">
                  <p>
                    Row {line.row_number}: {line.manufacturer} {line.original_part_number} —{' '}
                    {line.identification_status}
                  </p>
                  <p className="text-xs text-[var(--muted)]">{line.error_message}</p>
                  <div className="mt-2 flex gap-2">
                    {line.candidate_ids?.[0] && (
                      <button
                        type="button"
                        disabled={busy}
                        className="rounded border border-[var(--line)] px-2 py-1"
                        onClick={() => void resolveLine(line, 'select_candidate')}
                      >
                        Select first candidate
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={busy}
                      className="rounded border border-[var(--line)] px-2 py-1"
                      onClick={() => void resolveLine(line, 'mark_not_found')}
                    >
                      Mark not found
                    </button>
                  </div>
                </li>
              ))}
              {unresolved.length === 0 && <p className="text-[var(--muted)]">No unresolved lines.</p>}
            </ul>
          </div>
        </section>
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
