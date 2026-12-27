import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import { API_BASE, apiFetch } from '../api/client'

import { PageShell } from '../components/PageShell'

type BomItem = { id: string; analysis_status: string; board?: { name: string } | null }
type RunSummary = {
  id: string
  bom_analysis_id: string | null
  visual_bom_id: string | null
  status: string
  methodology_version: string
  coverage: Record<string, number | string> | null
  summary: Record<string, number> | null
  completed_at: string | null
  created_at: string
}

type MaterialResult = {
  id: string
  material_name: string
  chemical_symbol: string | null
  crm: boolean | null
  srm: boolean | null
  precious: boolean | null
  result_status: string
  verified_mass_g: number | null
  declared_mass_g: number | null
  estimated_mass_g: number | null
  range_low_g: number | null
  range_high_g: number | null
  unknown: boolean
  component_instance_count: number
  provenance: {
    lines?: Record<string, unknown>[]
    methodology_version?: string
    formula?: string
  } | null
}

type RunDetail = RunSummary & {
  results: MaterialResult[]
  report_payload?: Record<string, unknown> | null
  validation_report?: Record<string, unknown> | null
}

function statusClass(status: string): string {
  const u = status.toUpperCase()
  if (u === 'VERIFIED') return 'bg-emerald-50 text-emerald-800'
  if (u === 'ESTIMATED') return 'bg-amber-50 text-amber-900'
  if (u === 'SOURCE_DECLARED') return 'bg-sky-50 text-sky-900'
  if (u === 'UNKNOWN' || u === 'PARTIALLY_KNOWN') return 'bg-slate-100 text-slate-700'
  return 'bg-rose-50 text-rose-800'
}

function fmt(n: number | null | undefined): string {
  if (n == null) return '—'
  return n.toPrecision(4)
}

export function MaterialAnalysisPage() {
  const [boms, setBoms] = useState<BomItem[]>([])
  const [selectedBom, setSelectedBom] = useState('')
  const [runs, setRuns] = useState<RunSummary[]>([])
  const [run, setRun] = useState<RunDetail | null>(null)
  const [selectedResult, setSelectedResult] = useState<MaterialResult | null>(null)
  const [filter, setFilter] = useState<'all' | 'crm' | 'srm' | 'precious' | 'unknown'>('all')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const loadBoms = async () => {
    const response = await apiFetch(`${API_BASE}/api/v1/bom`)
    if (!response.ok) return
    const body = await response.json()
    setBoms(body.items ?? [])
  }

  const loadRuns = async (bomId?: string) => {
    const q = bomId ? `?bom_analysis_id=${bomId}` : ''
    const response = await apiFetch(`${API_BASE}/api/v1/estimation/runs${q}`)
    if (!response.ok) return
    const body = await response.json()
    setRuns(body.items ?? [])
  }

  const loadRun = async (id: string) => {
    const response = await apiFetch(`${API_BASE}/api/v1/estimation/runs/${id}`)
    if (!response.ok) throw new Error('Failed to load estimation run')
    const body = (await response.json()) as RunDetail
    setRun(body)
    setSelectedResult(null)
  }

  useEffect(() => {
    void loadBoms()
    void loadRuns()
  }, [])

  const runEstimation = async () => {
    if (!selectedBom) {
      setError('Select a BOM analysis first')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const response = await apiFetch(`${API_BASE}/api/v1/estimation/runs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bom_analysis_id: selectedBom }),
      })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail ?? 'Estimation failed')
      }
      const body = (await response.json()) as RunDetail
      setRun(body)
      await loadRuns(selectedBom)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Estimation failed')
    } finally {
      setBusy(false)
    }
  }

  const filtered = useMemo(() => {
    if (!run) return []
    return run.results.filter((r) => {
      if (filter === 'crm') return !!r.crm
      if (filter === 'srm') return !!r.srm
      if (filter === 'precious') return !!r.precious
      if (filter === 'unknown')
        return r.unknown || ['UNKNOWN', 'PARTIALLY_KNOWN', 'REQUIRES_REVIEW'].includes(r.result_status)
      return true
    })
  }, [run, filter])

  const coverage = run?.coverage

  return (
    <PageShell
      title="Material Analysis"
      description="Evidence-based material inventory from BOM quantities, component mass, and composition. Verified and estimated quantities stay separate; missing values stay UNKNOWN."
    >
      {error && (
        <p className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
          {error}
        </p>
      )}

      <div className="mb-6 grid gap-4 md:grid-cols-2">
        <label className="block text-sm">
          <span className="text-[var(--muted)]">BOM analysis</span>
          <select
            className="mt-1 w-full rounded-md border border-[var(--line)] bg-white px-3 py-2"
            value={selectedBom}
            onChange={(e) => {
              setSelectedBom(e.target.value)
              void loadRuns(e.target.value || undefined)
            }}
          >
            <option value="">Select…</option>
            {boms.map((b) => (
              <option key={b.id} value={b.id}>
                {(b.board?.name ?? 'BOM') + ` — ${b.analysis_status} (${b.id.slice(0, 8)})`}
              </option>
            ))}
          </select>
        </label>
        <div className="flex items-end gap-2">
          <button
            type="button"
            disabled={busy || !selectedBom}
            onClick={() => void runEstimation()}
            className="rounded-md bg-[var(--brand)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            {busy ? 'Running…' : 'Run material estimation'}
          </button>
          <Link to="/bom" className="text-sm text-[var(--brand-dark)] underline">
            Open BOM Analysis
          </Link>
        </div>
      </div>

      {runs.length > 0 && (
        <div className="mb-6">
          <h3 className="mb-2 text-sm font-semibold text-[var(--ink)]">Estimation history</h3>
          <ul className="space-y-1 text-sm">
            {runs.slice(0, 8).map((r) => (
              <li key={r.id}>
                <button
                  type="button"
                  className="text-[var(--brand-dark)] underline"
                  onClick={() => void loadRun(r.id).catch((e) => setError(String(e)))}
                >
                  {r.id.slice(0, 8)}… — {r.methodology_version} —{' '}
                  {r.completed_at ?? r.created_at}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {run && (
        <>
          <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ['Total qty', coverage?.total_component_quantity],
              ['With mass', coverage?.components_with_known_mass_qty],
              ['With composition', coverage?.components_with_known_composition_qty],
              ['Mass + composition', coverage?.components_with_mass_and_composition_qty],
              ['Partial composition', coverage?.components_with_partial_composition_qty],
              ['Unknown composition', coverage?.components_with_unknown_composition_qty],
              ['CRM rows', run.summary?.crm_materials],
              ['Unknown rows', run.summary?.unknown_rows],
            ].map(([label, value]) => (
              <div key={String(label)} className="rounded-md border border-[var(--line)] px-3 py-2">
                <p className="text-xs uppercase tracking-wide text-[var(--muted)]">{label}</p>
                <p className="mt-1 text-lg font-semibold tabular-nums">{fmt(value as number)}</p>
              </div>
            ))}
          </div>

          <p className="mb-3 text-xs text-[var(--muted)]">
            Methodology {run.methodology_version}. Missing mass/composition is never treated as
            zero. Declared ≠ verified ≠ estimated.
          </p>

          <div className="mb-3 flex flex-wrap gap-2 text-sm">
            {(['all', 'crm', 'srm', 'precious', 'unknown'] as const).map((f) => (
              <button
                key={f}
                type="button"
                onClick={() => setFilter(f)}
                className={[
                  'rounded-md px-3 py-1 capitalize',
                  filter === f ? 'bg-teal-50 font-medium text-[var(--brand-dark)]' : 'text-[var(--muted)]',
                ].join(' ')}
              >
                {f}
              </button>
            ))}
          </div>

          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-[var(--line)] text-xs uppercase text-[var(--muted)]">
                <tr>
                  <th className="py-2 pr-3">Material</th>
                  <th className="py-2 pr-3">Flags</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Verified g</th>
                  <th className="py-2 pr-3">Declared g</th>
                  <th className="py-2 pr-3">Estimated g</th>
                  <th className="py-2 pr-3">Range g</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((r) => (
                  <tr
                    key={r.id}
                    className="cursor-pointer border-b border-[var(--line)] hover:bg-slate-50"
                    onClick={() => setSelectedResult(r)}
                  >
                    <td className="py-2 pr-3">
                      {r.material_name}
                      {r.chemical_symbol ? ` (${r.chemical_symbol})` : ''}
                    </td>
                    <td className="py-2 pr-3 text-xs">
                      {[r.crm && 'CRM', r.srm && 'SRM', r.precious && 'Precious']
                        .filter(Boolean)
                        .join(' · ') || '—'}
                    </td>
                    <td className="py-2 pr-3">
                      <span className={`rounded px-2 py-0.5 text-xs ${statusClass(r.result_status)}`}>
                        {r.result_status}
                      </span>
                    </td>
                    <td className="py-2 pr-3 tabular-nums">{fmt(r.verified_mass_g)}</td>
                    <td className="py-2 pr-3 tabular-nums">{fmt(r.declared_mass_g)}</td>
                    <td className="py-2 pr-3 tabular-nums">{fmt(r.estimated_mass_g)}</td>
                    <td className="py-2 pr-3 tabular-nums">
                      {r.range_low_g != null
                        ? `${fmt(r.range_low_g)}–${fmt(r.range_high_g)}`
                        : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {selectedResult && (
            <div className="mt-6 rounded-md border border-[var(--line)] bg-slate-50 p-4 text-sm">
              <h3 className="font-semibold text-[var(--ink)]">
                Provenance — {selectedResult.material_name}
              </h3>
              <p className="mt-1 text-[var(--muted)]">
                {selectedResult.provenance?.formula ?? 'qty × mass × fraction'}
              </p>
              <pre className="mt-3 max-h-64 overflow-auto rounded bg-white p-3 text-xs">
                {JSON.stringify(selectedResult.provenance, null, 2)}
              </pre>
            </div>
          )}
        </>
      )}

      {!run && (
        <p className="text-sm text-[var(--muted)]">
          Select a BOM analysis and run estimation, or open a prior run from history. Component
          mass and composition evidence can also be managed via the estimation API.
        </p>
      )}
    </PageShell>
  )
}
