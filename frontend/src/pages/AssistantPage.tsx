import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { API_BASE, apiFetch } from '../api/client'

import { PageShell } from '../components/PageShell'

type Evidence = {
  source_type: string
  source_id: string | null
  related_component_id?: string | null
  related_material_id?: string | null
  verification_status?: string | null
  statement: string
  route?: string | null
  value?: unknown
}

type ChatTurn = {
  role: 'user' | 'assistant'
  content: string
  intent?: string | null
  evidence?: Evidence[]
  warnings?: string[]
  clarification_needed?: boolean
  provider_meta?: Record<string, unknown>
}

type BomItem = { id: string; analysis_status: string; board?: { name: string } | null }
type EstItem = { id: string; methodology_version: string }
type VisualItem = { id: string; status: string }

export function AssistantPage() {
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [turns, setTurns] = useState<ChatTurn[]>([])
  const [input, setInput] = useState('')
  const [boms, setBoms] = useState<BomItem[]>([])
  const [runs, setRuns] = useState<EstItem[]>([])
  const [visuals, setVisuals] = useState<VisualItem[]>([])
  const [bomId, setBomId] = useState('')
  const [runId, setRunId] = useState('')
  const [visualId, setVisualId] = useState('')
  const [compareBomB, setCompareBomB] = useState('')
  const [capabilities, setCapabilities] = useState<{
    suggested_questions?: string[]
    provider?: Record<string, unknown>
  } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [expanded, setExpanded] = useState<number | null>(null)

  useEffect(() => {
    void (async () => {
      const [cap, bomRes, estRes, visRes] = await Promise.all([
        apiFetch(`${API_BASE}/api/v1/assistant/capabilities`),
        apiFetch(`${API_BASE}/api/v1/bom`),
        apiFetch(`${API_BASE}/api/v1/estimation/runs`),
        apiFetch(`${API_BASE}/api/v1/vision/visual-boms`),
      ])
      if (cap.ok) setCapabilities(await cap.json())
      if (bomRes.ok) setBoms((await bomRes.json()).items ?? [])
      if (estRes.ok) setRuns((await estRes.json()).items ?? [])
      if (visRes.ok) setVisuals((await visRes.json()).items ?? [])
    })()
  }, [])

  const ensureConversation = async (): Promise<string> => {
    if (conversationId) return conversationId
    const response = await apiFetch(`${API_BASE}/api/v1/assistant/conversations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: 'RECYCLAI Assistant',
        bom_analysis_id: bomId || null,
        estimation_run_id: runId || null,
        visual_bom_id: visualId || null,
      }),
    })
    if (!response.ok) throw new Error('Failed to create conversation')
    const body = await response.json()
    setConversationId(body.id)
    return body.id as string
  }

  const syncContext = async (id: string) => {
    await apiFetch(`${API_BASE}/api/v1/assistant/conversations/${id}/context`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        bom_analysis_id: bomId || null,
        estimation_run_id: runId || null,
        visual_bom_id: visualId || null,
      }),
    })
  }

  const send = async (text: string) => {
    const content = text.trim()
    if (!content) return
    setBusy(true)
    setError(null)
    setTurns((prev) => [...prev, { role: 'user', content }])
    setInput('')
    try {
      const id = await ensureConversation()
      await syncContext(id)
      const response = await apiFetch(`${API_BASE}/api/v1/assistant/conversations/${id}/messages`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          content,
          compare_bom_b_id: compareBomB || null,
        }),
      })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail ?? 'Assistant request failed')
      }
      const body = await response.json()
      setTurns((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: body.answer,
          intent: body.intent,
          evidence: body.evidence ?? [],
          warnings: body.warnings ?? [],
          clarification_needed: body.clarification_needed,
          provider_meta: body.provider_meta,
        },
      ])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Request failed')
    } finally {
      setBusy(false)
    }
  }

  const provider = capabilities?.provider

  return (
    <PageShell
      title="Assistant"
      description="Evidence-grounded questions about RECYCLAI analyses. Answers use stored records only; missing values stay UNKNOWN. LLM polish is optional."
    >
      {error && (
        <p className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
          {error}
        </p>
      )}

      <div className="mb-4 grid gap-3 md:grid-cols-2">
        <label className="block text-sm">
          <span className="text-[var(--muted)]">BOM analysis context</span>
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
          <span className="text-[var(--muted)]">Estimation run</span>
          <select
            className="mt-1 w-full rounded-md border border-[var(--line)] bg-white px-3 py-2"
            value={runId}
            onChange={(e) => setRunId(e.target.value)}
          >
            <option value="">None</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.id.slice(0, 8)}… — {r.methodology_version}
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
        <label className="block text-sm">
          <span className="text-[var(--muted)]">Compare BOM B (optional)</span>
          <select
            className="mt-1 w-full rounded-md border border-[var(--line)] bg-white px-3 py-2"
            value={compareBomB}
            onChange={(e) => setCompareBomB(e.target.value)}
          >
            <option value="">None</option>
            {boms.map((b) => (
              <option key={b.id} value={b.id}>
                {(b.board?.name ?? 'BOM') + ` (${b.id.slice(0, 8)})`}
              </option>
            ))}
          </select>
        </label>
      </div>

      <p className="mb-3 text-xs text-[var(--muted)]">
        Provider: {String(provider?.configured_provider ?? 'none')} · available=
        {String(provider?.available ?? false)} · deterministic=
        {String(provider?.deterministic_mode ?? true)}
      </p>

      <div className="mb-4 flex flex-wrap gap-2">
        {(capabilities?.suggested_questions ?? []).map((q) => (
          <button
            key={q}
            type="button"
            disabled={busy}
            className="rounded-full border border-[var(--line)] px-3 py-1 text-xs text-[var(--muted)] hover:bg-slate-50"
            onClick={() => void send(q)}
          >
            {q}
          </button>
        ))}
      </div>

      <div className="mb-4 max-h-[28rem] space-y-3 overflow-y-auto rounded-md border border-[var(--line)] bg-slate-50 p-3">
        {turns.length === 0 && (
          <p className="text-sm text-[var(--muted)]">
            Ask a question about the selected analysis. Without an LLM, deterministic retrieval still
            answers from stored data.
          </p>
        )}
        {turns.map((t, idx) => (
          <div
            key={`${t.role}-${idx}`}
            className={[
              'rounded-md px-3 py-2 text-sm',
              t.role === 'user' ? 'ml-8 bg-white' : 'mr-4 bg-teal-50',
            ].join(' ')}
          >
            <p className="text-xs font-semibold uppercase text-[var(--muted)]">{t.role}</p>
            {t.intent && (
              <p className="text-xs text-[var(--brand-dark)]">
                Intent: {t.intent}
                {t.clarification_needed ? ' · needs clarification' : ''}
              </p>
            )}
            <pre className="mt-1 whitespace-pre-wrap font-sans text-sm text-[var(--ink)]">{t.content}</pre>
            {t.warnings && t.warnings.length > 0 && (
              <ul className="mt-2 list-disc pl-4 text-xs text-amber-900">
                {t.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            )}
            {t.evidence && t.evidence.length > 0 && (
              <div className="mt-2">
                <button
                  type="button"
                  className="text-xs text-[var(--brand-dark)] underline"
                  onClick={() => setExpanded(expanded === idx ? null : idx)}
                >
                  {expanded === idx ? 'Hide' : 'Show'} evidence ({t.evidence.length})
                </button>
                {expanded === idx && (
                  <ul className="mt-2 space-y-2 text-xs">
                    {t.evidence.map((e, i) => (
                      <li key={`${e.source_id}-${i}`} className="rounded border border-[var(--line)] bg-white p-2">
                        <p className="font-medium">
                          {e.source_type}
                          {e.verification_status ? ` · ${e.verification_status}` : ''}
                        </p>
                        <p>{e.statement}</p>
                        {e.route && (
                          <Link className="text-[var(--brand-dark)] underline" to={e.route}>
                            Open record
                          </Link>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>
        ))}
      </div>

      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          void send(input)
        }}
      >
        <input
          className="flex-1 rounded-md border border-[var(--line)] px-3 py-2 text-sm"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about materials, BOM coverage, estimation provenance…"
          disabled={busy}
        />
        <button
          type="submit"
          disabled={busy || !input.trim()}
          className="rounded-md bg-[var(--brand)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {busy ? '…' : 'Send'}
        </button>
      </form>
    </PageShell>
  )
}
