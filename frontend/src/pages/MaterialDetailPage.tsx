import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { API_BASE, apiFetch } from '../api/client'

import { PageShell } from '../components/PageShell'

type MaterialDetail = {
  id: string
  standardized_name: string
  canonical_key: string
  chemical_symbol: string | null
  chemical_formula: string | null
  atomic_number: number | null
  description: string | null
  is_crm: boolean
  is_srm: boolean
  is_precious: boolean
  manually_verified: boolean
  aliases: { alias: string; alias_type: string }[]
  classifications: {
    id: string
    classification_type: string
    regulatory_reference: string
    regulatory_version: string
    effective_from: string | null
    effective_until: string | null
    verification_status: string
    notes: string | null
  }[]
  sources: {
    id: string
    title: string
    publisher: string
    source_url: string
    verification_status: string
  }[]
}

export function MaterialDetailPage() {
  const { materialId } = useParams()
  const [material, setMaterial] = useState<MaterialDetail | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!materialId) return
    void apiFetch(`${API_BASE}/api/v1/materials/${materialId}`)
      .then(async (response) => {
        if (!response.ok) throw new Error('Material not found')
        return response.json()
      })
      .then(setMaterial)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : 'Load failed'))
  }, [materialId])

  return (
    <PageShell
      title={material?.standardized_name ?? 'Material detail'}
      description="Identity, chemical information, CRM/SRM/precious status, regulatory references, and sources."
    >
      <p className="mb-4 text-sm">
        <Link to="/knowledge" className="text-[var(--brand-dark)] hover:underline">
          ← Back to knowledge base
        </Link>
      </p>
      {error && (
        <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      )}
      {!material && !error && <p className="text-sm text-[var(--muted)]">Loading…</p>}
      {material && (
        <div className="space-y-6 text-sm">
          <section className="grid gap-3 sm:grid-cols-2">
            <Field label="Canonical key" value={material.canonical_key} />
            <Field label="Symbol" value={material.chemical_symbol ?? '—'} />
            <Field label="Formula" value={material.chemical_formula ?? '—'} />
            <Field label="Atomic number" value={material.atomic_number?.toString() ?? '—'} />
          </section>

          <section className="flex flex-wrap gap-2">
            <StatusChip active={material.is_crm} label="CRM" />
            <StatusChip active={material.is_srm} label="SRM" />
            <StatusChip active={material.is_precious} label="Precious" />
            <StatusChip active={material.manually_verified} label="Manually verified" />
          </section>

          <section>
            <h3 className="font-semibold">Aliases</h3>
            <ul className="mt-2 list-disc pl-5 text-[var(--muted)]">
              {material.aliases.map((alias) => (
                <li key={`${alias.alias}-${alias.alias_type}`}>
                  {alias.alias} <span className="text-xs">({alias.alias_type})</span>
                </li>
              ))}
            </ul>
          </section>

          <section>
            <h3 className="font-semibold">Classification history</h3>
            <div className="mt-2 space-y-3">
              {material.classifications.map((row) => (
                <div key={row.id} className="rounded-lg border border-[var(--line)] p-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{row.classification_type}</span>
                    <VerificationBadge status={row.verification_status} />
                    {row.effective_until && (
                      <span className="text-xs text-amber-700">historical / ended {row.effective_until}</span>
                    )}
                  </div>
                  <p className="mt-1 text-[var(--muted)]">{row.regulatory_reference}</p>
                  <p className="text-xs text-[var(--muted)]">Version: {row.regulatory_version}</p>
                  {row.notes && <p className="mt-2 text-xs">{row.notes}</p>}
                </div>
              ))}
            </div>
          </section>

          <section>
            <h3 className="font-semibold">Sources</h3>
            <ul className="mt-2 space-y-2">
              {material.sources.map((source) => (
                <li key={source.id} className="rounded-lg border border-[var(--line)] p-3">
                  <p className="font-medium">{source.title}</p>
                  <p className="text-xs text-[var(--muted)]">{source.publisher}</p>
                  <a
                    href={source.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-xs text-[var(--brand-dark)] hover:underline"
                  >
                    {source.source_url}
                  </a>
                  <p className="mt-1 text-xs">
                    Verification: <VerificationBadge status={source.verification_status} />
                  </p>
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

function StatusChip({ active, label }: { active: boolean; label: string }) {
  return (
    <span
      className={[
        'rounded-full px-3 py-1 text-xs font-medium',
        active ? 'bg-teal-50 text-teal-800' : 'bg-slate-100 text-slate-500',
      ].join(' ')}
    >
      {label}: {active ? 'yes' : 'no'}
    </span>
  )
}

function VerificationBadge({ status }: { status: string }) {
  const verified = status === 'verified'
  return (
    <span className={verified ? 'text-teal-700' : 'text-amber-700'}>
      {verified ? 'verified' : status}
    </span>
  )
}
