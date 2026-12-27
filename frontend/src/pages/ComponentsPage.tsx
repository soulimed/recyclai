import { useState } from 'react'
import { Link } from 'react-router-dom'

import { API_BASE, apiFetch } from '../api/client'

import { PageShell } from '../components/PageShell'

type ComponentSummary = {
  id: string
  part_number: string
  component_name: string | null
  identification_status: string
  is_synthetic_fixture: boolean
  manufacturer: { name: string } | null
}

type IdentifyResponse = {
  status: string
  message?: string | null
  component?: { id: string } | null
  candidates: ComponentSummary[]
  provider_notes: { provider: string; status: string; message?: string }[]
}

export function ComponentsPage() {
  const [manufacturer, setManufacturer] = useState('')
  const [partNumber, setPartNumber] = useState('')
  const [markings, setMarkings] = useState('')
  const [result, setResult] = useState<IdentifyResponse | null>(null)
  const [items, setItems] = useState<ComponentSummary[]>([])
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const identify = async () => {
    setBusy(true)
    setError(null)
    try {
      const response = await apiFetch(`${API_BASE}/api/v1/components/identify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          manufacturer: manufacturer || null,
          part_number: partNumber || null,
          markings: markings || null,
        }),
      })
      if (!response.ok) throw new Error(await response.text())
      const body = (await response.json()) as IdentifyResponse
      setResult(body)
      const list = await apiFetch(`${API_BASE}/api/v1/components?limit=50`)
      const listed = await list.json()
      setItems(listed.items)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Identify failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <PageShell
      title="Component Intelligence"
      description="Identify components by manufacturer, part number, or marking. Evidence and material mappings come from declared sources only — synthetic fixtures are labelled."
    >
      <div className="space-y-6">
        <div className="grid gap-3 sm:grid-cols-3">
          <label className="text-sm">
            <span className="text-[var(--muted)]">Manufacturer</span>
            <input
              className="mt-1 w-full rounded-md border border-[var(--line)] px-3 py-2"
              value={manufacturer}
              onChange={(e) => setManufacturer(e.target.value)}
              placeholder="Texas Instruments"
            />
          </label>
          <label className="text-sm">
            <span className="text-[var(--muted)]">Part number</span>
            <input
              className="mt-1 w-full rounded-md border border-[var(--line)] px-3 py-2"
              value={partNumber}
              onChange={(e) => setPartNumber(e.target.value)}
              placeholder="LM7805CT"
            />
          </label>
          <label className="text-sm">
            <span className="text-[var(--muted)]">Markings</span>
            <input
              className="mt-1 w-full rounded-md border border-[var(--line)] px-3 py-2"
              value={markings}
              onChange={(e) => setMarkings(e.target.value)}
              placeholder="optional OCR text"
            />
          </label>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={() => void identify()}
          className="rounded-md bg-[var(--brand)] px-4 py-2 text-sm font-medium text-white hover:bg-[var(--brand-dark)] disabled:opacity-60"
        >
          {busy ? 'Identifying…' : 'Identify component'}
        </button>

        {error && (
          <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
        )}

        {result && (
          <div className="rounded-lg border border-[var(--line)] p-4 text-sm">
            <p>
              Status: <strong>{result.status}</strong>
            </p>
            {result.message && <p className="mt-1 text-[var(--muted)]">{result.message}</p>}
            {result.component && (
              <p className="mt-2">
                <Link className="text-[var(--brand-dark)] hover:underline" to={`/components/${result.component.id}`}>
                  Open identified component
                </Link>
              </p>
            )}
            {result.candidates.length > 1 && (
              <ul className="mt-3 list-disc pl-5">
                {result.candidates.map((c) => (
                  <li key={c.id}>
                    <Link to={`/components/${c.id}`} className="hover:underline">
                      {c.manufacturer?.name} {c.part_number}
                    </Link>{' '}
                    ({c.identification_status})
                  </li>
                ))}
              </ul>
            )}
            <div className="mt-3 text-xs text-[var(--muted)]">
              {result.provider_notes.map((note) => (
                <p key={`${note.provider}-${note.status}`}>
                  {note.provider}: {note.status}
                  {note.message ? ` — ${note.message}` : ''}
                </p>
              ))}
            </div>
          </div>
        )}

        <div className="overflow-hidden rounded-lg border border-[var(--line)]">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-[var(--muted)]">
              <tr>
                <th className="px-3 py-2">Part</th>
                <th className="px-3 py-2">Manufacturer</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Fixture</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} className="border-t border-[var(--line)]">
                  <td className="px-3 py-2">
                    <Link to={`/components/${item.id}`} className="font-medium text-[var(--brand-dark)] hover:underline">
                      {item.part_number}
                    </Link>
                  </td>
                  <td className="px-3 py-2">{item.manufacturer?.name ?? '—'}</td>
                  <td className="px-3 py-2">{item.identification_status}</td>
                  <td className="px-3 py-2">{item.is_synthetic_fixture ? 'synthetic' : '—'}</td>
                </tr>
              ))}
              {items.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-3 py-4 text-[var(--muted)]">
                    No components yet. Run an identification.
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
