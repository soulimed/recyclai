import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { API_BASE, apiFetch } from '../api/client'

import { PageShell } from '../components/PageShell'

type ComponentDetail = {
  id: string
  part_number: string
  component_name: string | null
  component_category: string | null
  package_type: string | null
  identification_status: string
  is_synthetic_fixture: boolean
  technical_specifications: Record<string, unknown> | null
  manufacturer: { name: string } | null
  materials: {
    id: string
    original_material_name: string
    material_id: string | null
    mass_fraction: string | null
    confidence: string
    evidence_type: string
    unresolved: boolean
    mapping_notes: string | null
    crm: boolean | null
    srm: boolean | null
    precious: boolean | null
  }[]
  evidence: {
    id: string
    evidence_type: string
    confidence: string
    extracted_text: string | null
    provider_name: string | null
  }[]
  datasheets: { id: string; title: string; source_url: string | null; verification_status: string }[]
  reviews: { id: string; action: string; reviewer_notes: string | null; new_status: string | null }[]
}

export function ComponentDetailPage() {
  const { componentId } = useParams()
  const [component, setComponent] = useState<ComponentDetail | null>(null)
  const [notes, setNotes] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const load = async () => {
    if (!componentId) return
    const response = await apiFetch(`${API_BASE}/api/v1/components/${componentId}`)
    if (!response.ok) throw new Error('Component not found')
    setComponent(await response.json())
  }

  useEffect(() => {
    void load().catch((err: unknown) => setError(err instanceof Error ? err.message : 'Load failed'))
  }, [componentId])

  const review = async (action: string) => {
    if (!componentId) return
    setBusy(true)
    setError(null)
    try {
      const response = await apiFetch(`${API_BASE}/api/v1/components/${componentId}/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, reviewer_notes: notes || null }),
      })
      if (!response.ok) throw new Error(await response.text())
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Review failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <PageShell
      title={component ? component.part_number : 'Component profile'}
      description="Technical identity, datasheets, material composition with CRM/SRM flags, and evidence trail."
    >
      <p className="mb-4 text-sm">
        <Link to="/components" className="text-[var(--brand-dark)] hover:underline">
          ← Back to components
        </Link>
      </p>
      {error && (
        <p className="mb-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      )}
      {!component && !error && <p className="text-sm text-[var(--muted)]">Loading…</p>}
      {component && (
        <div className="space-y-6 text-sm">
          {component.is_synthetic_fixture && (
            <p className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-amber-900">
              Synthetic fixture — not an official manufacturer API result.
            </p>
          )}
          <section className="grid gap-3 sm:grid-cols-2">
            <Field label="Manufacturer" value={component.manufacturer?.name ?? '—'} />
            <Field label="Status" value={component.identification_status} />
            <Field label="Name" value={component.component_name ?? '—'} />
            <Field label="Category" value={component.component_category ?? '—'} />
            <Field label="Package" value={component.package_type ?? '—'} />
          </section>

          {component.technical_specifications && (
            <section>
              <h3 className="font-semibold">Technical specifications</h3>
              <pre className="mt-2 overflow-auto rounded bg-slate-50 p-3 text-xs">
                {JSON.stringify(component.technical_specifications, null, 2)}
              </pre>
            </section>
          )}

          <section>
            <h3 className="font-semibold">Materials</h3>
            <div className="mt-2 space-y-2">
              {component.materials.map((m) => (
                <div key={m.id} className="rounded-lg border border-[var(--line)] p-3">
                  <p className="font-medium">
                    {m.original_material_name}
                    {m.unresolved ? ' (unresolved mapping)' : ''}
                  </p>
                  <p className="text-xs text-[var(--muted)]">
                    fraction={m.mass_fraction ?? '—'} · evidence={m.evidence_type} · confidence={m.confidence}
                  </p>
                  <p className="text-xs">
                    CRM={String(m.crm)} · SRM={String(m.srm)} · Precious={String(m.precious)}
                  </p>
                  {m.mapping_notes && <p className="mt-1 text-xs">{m.mapping_notes}</p>}
                  {m.material_id && (
                    <Link className="text-xs text-[var(--brand-dark)] hover:underline" to={`/knowledge/${m.material_id}`}>
                      Open material KB record
                    </Link>
                  )}
                </div>
              ))}
              {component.materials.length === 0 && (
                <p className="text-[var(--muted)]">No material declarations attached.</p>
              )}
            </div>
          </section>

          <section>
            <h3 className="font-semibold">Evidence</h3>
            <ul className="mt-2 space-y-2">
              {component.evidence.map((e) => (
                <li key={e.id} className="rounded border border-[var(--line)] p-3 text-xs">
                  <p>
                    {e.evidence_type} · {e.confidence} · {e.provider_name}
                  </p>
                  <p className="text-[var(--muted)]">{e.extracted_text}</p>
                </li>
              ))}
            </ul>
          </section>

          <section>
            <h3 className="font-semibold">Datasheets</h3>
            <ul className="mt-2 list-disc pl-5">
              {component.datasheets.map((d) => (
                <li key={d.id}>
                  {d.title} ({d.verification_status})
                  {d.source_url ? ` — ${d.source_url}` : ''}
                </li>
              ))}
              {component.datasheets.length === 0 && <li className="text-[var(--muted)]">None linked</li>}
            </ul>
          </section>

          <section className="space-y-3">
            <h3 className="font-semibold">Manual review</h3>
            <textarea
              className="w-full rounded-md border border-[var(--line)] px-3 py-2"
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Reviewer notes"
            />
            <div className="flex flex-wrap gap-2">
              <button type="button" disabled={busy} onClick={() => void review('confirm')} className="rounded-md bg-[var(--brand)] px-3 py-2 text-white">
                Confirm
              </button>
              <button type="button" disabled={busy} onClick={() => void review('reject')} className="rounded-md border border-[var(--line)] px-3 py-2">
                Reject
              </button>
              <button type="button" disabled={busy} onClick={() => void review('needs_review')} className="rounded-md border border-[var(--line)] px-3 py-2">
                Mark needs review
              </button>
            </div>
            <ul className="text-xs text-[var(--muted)]">
              {component.reviews.map((r) => (
                <li key={r.id}>
                  {r.action} → {r.new_status}: {r.reviewer_notes}
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </PageShell>
  )
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs uppercase tracking-wide text-[var(--muted)]">{label}</p>
      <p className="mt-1 font-medium">{value}</p>
    </div>
  )
}
