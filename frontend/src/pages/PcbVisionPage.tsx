import { useEffect, useMemo, useRef, useState, type MouseEvent } from 'react'
import { Link } from 'react-router-dom'

import { API_BASE, apiFetch } from '../api/client'

import { PageShell } from '../components/PageShell'

type OcrResult = {
  id: string
  raw_text: string | null
  normalized_text: string | null
  ocr_confidence: number | null
  recognition_status: string
}

type Match = {
  id: string
  component_id: string | null
  rank: number
  matching_method: string
  match_score: number
  manufacturer_name: string | null
  part_number: string | null
  uncertainty_reason: string | null
  is_selected: boolean
}

type Detection = {
  id: string
  detection_class: string
  bounding_box: { x1: number; y1: number; x2: number; y2: number }
  detection_confidence: number
  crop_path: string | null
  identification_status?: string
  identification_confidence?: number | null
  selected_component_id?: string | null
  match_source?: string | null
  corrected_ocr_text?: string | null
  ocr_results: OcrResult[]
  matches?: Match[]
}

type VisionDetail = {
  id: string
  processing_status: string
  mode: string
  message: string | null
  model_version: string | null
  detection_count: number
  disclaimer: string
  detections: Detection[]
}

type ReviewRow = {
  id: string
  action: string
  previous_status: string | null
  new_status: string | null
  notes: string | null
  created_at: string
}

export function PcbVisionPage() {
  const [file, setFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [result, setResult] = useState<VisionDetail | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [models, setModels] = useState<Record<string, unknown> | null>(null)
  const [reviews, setReviews] = useState<ReviewRow[]>([])
  const [ocrEdit, setOcrEdit] = useState('')
  const [notes, setNotes] = useState('')
  const [visualBomId, setVisualBomId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const imageRef = useRef<HTMLImageElement | null>(null)

  useEffect(() => {
    void apiFetch(`${API_BASE}/api/v1/vision/models`)
      .then((r) => r.json())
      .then(setModels)
      .catch(() => setModels(null))
  }, [])

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null)
      return
    }
    const url = URL.createObjectURL(file)
    setPreviewUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  const selected = useMemo(
    () => result?.detections.find((d) => d.id === selectedId) ?? null,
    [result, selectedId],
  )

  const reloadAnalysis = async (id: string) => {
    const response = await apiFetch(`${API_BASE}/api/v1/vision/analyses/${id}`)
    if (!response.ok) throw new Error('Failed to reload analysis')
    const body = (await response.json()) as VisionDetail
    setResult(body)
    return body
  }

  const isConfirmedIdentity = (status?: string, matchSource?: string | null) =>
    status === 'IDENTIFIED' && matchSource === 'human_reviewed'

  const drawOverlay = () => {
    const canvas = canvasRef.current
    const img = imageRef.current
    if (!canvas || !img || !img.complete) return
    canvas.width = img.naturalWidth
    canvas.height = img.naturalHeight
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    ctx.clearRect(0, 0, canvas.width, canvas.height)
    ctx.drawImage(img, 0, 0)
    for (const det of result?.detections ?? []) {
      const { x1, y1, x2, y2 } = det.bounding_box
      const active = det.id === selectedId
      const status = det.identification_status ?? 'DETECTED'
      const uncertain = status === 'REQUIRES_REVIEW'
      const confirmed = isConfirmedIdentity(status, det.match_source)
      // Confirmed identity = green; uncertain review = amber; raw detection = red
      const color = confirmed ? '#16a34a' : uncertain ? '#f59e0b' : active ? '#f97316' : '#ef4444'
      ctx.strokeStyle = color
      ctx.lineWidth = active ? 3 : 2
      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1)
      ctx.fillStyle = color
      ctx.font = '14px sans-serif'
      const confPct = `${(det.detection_confidence * 100).toFixed(0)}%`
      ctx.fillText(`${det.detection_class} ${confPct} ${status}`, x1 + 4, y1 + 16)
    }
  }

  useEffect(() => {
    drawOverlay()
  }, [result, selectedId, previewUrl])

  useEffect(() => {
    if (!selectedId) {
      setReviews([])
      return
    }
    void apiFetch(`${API_BASE}/api/v1/vision/detections/${selectedId}/reviews`)
      .then((r) => (r.ok ? r.json() : []))
      .then(setReviews)
      .catch(() => setReviews([]))
    const det = result?.detections.find((d) => d.id === selectedId)
    setOcrEdit(det?.corrected_ocr_text || det?.ocr_results[0]?.raw_text || '')
  }, [selectedId, result])

  const runAnalyze = async () => {
    if (!file) {
      setError('Choose a PCB photograph first')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const form = new FormData()
      form.append('file', file)
      const response = await apiFetch(`${API_BASE}/api/v1/vision/analyze`, { method: 'POST', body: form })
      if (!response.ok) throw new Error(await response.text())
      const body = (await response.json()) as VisionDetail
      setResult(body)
      setSelectedId(body.detections[0]?.id ?? null)
      setVisualBomId(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analysis failed')
    } finally {
      setBusy(false)
    }
  }

  const associateAll = async () => {
    if (!result) return
    setBusy(true)
    setError(null)
    try {
      const response = await apiFetch(`${API_BASE}/api/v1/vision/analyses/${result.id}/associate`, {
        method: 'POST',
      })
      if (!response.ok) throw new Error(await response.text())
      await reloadAnalysis(result.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Associate failed')
    } finally {
      setBusy(false)
    }
  }

  const review = async (action: string, matchId?: string, componentId?: string | null) => {
    if (!selectedId || !result) return
    setBusy(true)
    setError(null)
    try {
      const response = await apiFetch(`${API_BASE}/api/v1/vision/detections/${selectedId}/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action,
          match_id: matchId ?? null,
          component_id: componentId ?? null,
          corrected_ocr: action === 'correct_ocr' ? ocrEdit : null,
          notes: notes || null,
        }),
      })
      if (!response.ok) throw new Error(await response.text())
      await reloadAnalysis(result.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Review failed')
    } finally {
      setBusy(false)
    }
  }

  const generateVisualBom = async () => {
    if (!result) return
    setBusy(true)
    setError(null)
    try {
      const assoc = await apiFetch(`${API_BASE}/api/v1/vision/analyses/${result.id}/associate`, {
        method: 'POST',
      })
      if (!assoc.ok) throw new Error(await assoc.text())
      await reloadAnalysis(result.id)
      const response = await apiFetch(`${API_BASE}/api/v1/vision/analyses/${result.id}/visual-bom`, {
        method: 'POST',
      })
      if (!response.ok) throw new Error(await response.text())
      const body = await response.json()
      setVisualBomId(body.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Visual BOM failed')
    } finally {
      setBusy(false)
    }
  }

  const onCanvasClick = (event: MouseEvent<HTMLCanvasElement>) => {
    if (!result?.detections.length || !canvasRef.current) return
    const rect = canvasRef.current.getBoundingClientRect()
    const scaleX = canvasRef.current.width / rect.width
    const scaleY = canvasRef.current.height / rect.height
    const x = (event.clientX - rect.left) * scaleX
    const y = (event.clientY - rect.top) * scaleY
    const hit = result.detections.find((d) => {
      const b = d.bounding_box
      return x >= b.x1 && x <= b.x2 && y >= b.y1 && y <= b.y2
    })
    if (hit) setSelectedId(hit.id)
  }

  const demoMode = Boolean(models?.demo_mode) || result?.mode === 'demo'
  const profile = (models?.inference_profile as { name?: string; global_confidence?: number } | undefined) ?? null

  return (
    <PageShell
      title="PCB Image Analyzer"
      description="Detect regions, OCR markings, Phase 2 candidates, human review, and Visual BOM — not chemical identification."
    >
      {demoMode && (
        <p className="mb-4 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Demonstration / unvalidated mode: detections may be empty without PCB-trained weights. Identification
          never invents part numbers.
        </p>
      )}
      {profile?.name && !demoMode && (
        <p className="mb-4 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800">
          Inference profile: <strong>{profile.name}</strong>
          {profile.global_confidence != null && <> · accept conf ≥ {(profile.global_confidence * 100).toFixed(0)}%</>}.
          Boxes are visual detections only — not confirmed part identities. Amber / REQUIRES_REVIEW = needs human
          review (including OCR exact matches). Only human confirm sets IDENTIFIED.
        </p>
      )}
      {error && (
        <p className="mb-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      )}

      <div className="grid gap-6 lg:grid-cols-[1.2fr_0.8fr]">
        <section className="space-y-3 text-sm">
          <label className="block">
            PCB photograph
            <input
              className="mt-1 block w-full"
              type="file"
              accept=".png,.jpg,.jpeg,.webp"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null)
                setResult(null)
              }}
            />
          </label>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy || !file}
              onClick={() => void runAnalyze()}
              className="rounded-md bg-[var(--brand)] px-4 py-2 text-white disabled:opacity-60"
            >
              {busy ? 'Working…' : 'Start analysis'}
            </button>
            <button
              type="button"
              disabled={busy || !result}
              onClick={() => void associateAll()}
              className="rounded-md border border-[var(--line)] px-3 py-2"
            >
              Associate components
            </button>
            <button
              type="button"
              disabled={busy || !result}
              onClick={() => void generateVisualBom()}
              className="rounded-md border border-[var(--line)] px-3 py-2"
            >
              Generate Visual BOM
            </button>
            {visualBomId && (
              <Link className="rounded-md border border-[var(--brand)] px-3 py-2 text-[var(--brand-dark)]" to={`/vision/bom/${visualBomId}`}>
                Open Visual BOM
              </Link>
            )}
          </div>

          <div className="relative overflow-auto rounded-lg border border-[var(--line)] bg-slate-950">
            {previewUrl ? (
              <>
                <img ref={imageRef} src={previewUrl} alt="PCB preview" className="hidden" onLoad={() => drawOverlay()} />
                <canvas
                  ref={canvasRef}
                  className="max-h-[70vh] w-full cursor-crosshair object-contain"
                  onClick={onCanvasClick}
                />
              </>
            ) : (
              <p className="p-8 text-center text-[var(--muted)]">Upload an image to preview</p>
            )}
          </div>
        </section>

        <section className="space-y-4 text-sm">
          {result && (
            <div className="rounded-lg border border-[var(--line)] p-3">
              <p>
                Status: <strong>{result.processing_status}</strong> · mode={result.mode}
              </p>
              <p className="text-xs text-[var(--muted)]">{result.disclaimer}</p>
              <p className="mt-2">
                Detections: {result.detection_count}
                {result.detections.some((d) => d.identification_status === 'REQUIRES_REVIEW') && (
                  <span className="text-[var(--muted)]">
                    {' '}
                    ·{' '}
                    {result.detections.filter((d) => d.identification_status === 'REQUIRES_REVIEW').length} uncertain
                    for review
                  </span>
                )}
              </p>
            </div>
          )}

          <div>
            <h3 className="font-semibold">Detections</h3>
            <p className="text-xs text-[var(--muted)]">
              Visual class ≠ part identity. Only human confirm / IDENTIFIED counts as confirmed.
            </p>
            <ul className="mt-2 max-h-40 space-y-1 overflow-auto">
              {(result?.detections ?? []).map((det) => (
                <li key={det.id}>
                  <button
                    type="button"
                    className={`w-full rounded border px-2 py-1 text-left ${
                      selectedId === det.id ? 'border-[var(--brand)] bg-slate-50' : 'border-[var(--line)]'
                    }`}
                    onClick={() => setSelectedId(det.id)}
                  >
                    {det.detection_class} · {(det.detection_confidence * 100).toFixed(0)}% ·{' '}
                    {det.identification_status ?? 'DETECTED'}
                    {det.identification_status === 'REQUIRES_REVIEW' ? ' (uncertain)' : ''}
                    {isConfirmedIdentity(det.identification_status, det.match_source) ? ' ✓ human-verified' : ''}
                  </button>
                </li>
              ))}
              {result && result.detections.length === 0 && (
                <li className="text-[var(--muted)]">No detections (demo without PCB weights).</li>
              )}
            </ul>
          </div>

          {selected && (
            <div className="space-y-3 rounded-lg border border-[var(--line)] p-3">
              <h3 className="font-semibold">Selected detection</h3>
              <p>Visual class: {selected.detection_class}</p>
              <p>Detection confidence: {(selected.detection_confidence * 100).toFixed(1)}%</p>
              <p>
                Status: {selected.identification_status}
                {selected.identification_status === 'DETECTED' && (
                  <span className="text-xs text-[var(--muted)]"> — detected only, not confirmed identity</span>
                )}
                {selected.identification_status === 'REQUIRES_REVIEW' && (
                  <span className="text-xs text-[var(--muted)]"> — below accept threshold; kept for review</span>
                )}
              </p>
              <p>
                Identification confidence:{' '}
                {selected.identification_confidence != null
                  ? selected.identification_confidence.toFixed(2)
                  : '—'}{' '}
                <span className="text-xs text-[var(--muted)]">(not fused with OCR/det)</span>
              </p>
              <p>Match source: {selected.match_source ?? '—'}</p>

              <div>
                <h4 className="font-medium">OCR</h4>
                {selected.ocr_results.map((ocr) => (
                  <div key={ocr.id} className="mt-1 rounded bg-slate-50 p-2 text-xs">
                    <p>Status: {ocr.recognition_status}</p>
                    <p>Raw: {ocr.raw_text ?? '—'}</p>
                    <p>
                      OCR confidence:{' '}
                      {ocr.ocr_confidence != null ? `${(ocr.ocr_confidence * 100).toFixed(1)}%` : '—'}
                    </p>
                  </div>
                ))}
                <label className="mt-2 block text-xs">
                  Correct OCR (original preserved)
                  <input
                    className="mt-1 w-full rounded border border-[var(--line)] px-2 py-1"
                    value={ocrEdit}
                    onChange={(e) => setOcrEdit(e.target.value)}
                  />
                </label>
              </div>

              <div>
                <h4 className="font-medium">Identification candidates</h4>
                <ul className="mt-1 space-y-1 text-xs">
                  {(selected.matches ?? []).map((m) => (
                    <li key={m.id} className="rounded border border-[var(--line)] p-2">
                      <p>
                        {m.manufacturer_name} {m.part_number} · {m.matching_method} · score {m.match_score}
                      </p>
                      <p className="text-[var(--muted)]">{m.uncertainty_reason}</p>
                      <button
                        type="button"
                        disabled={busy}
                        className="mt-1 rounded border border-[var(--line)] px-2 py-0.5"
                        onClick={() => void review('confirm', m.id, m.component_id)}
                      >
                        Confirm this candidate
                      </button>
                    </li>
                  ))}
                  {(selected.matches ?? []).length === 0 && (
                    <li className="text-[var(--muted)]">No candidates — run Associate or correct OCR.</li>
                  )}
                </ul>
              </div>

              <textarea
                className="w-full rounded border border-[var(--line)] px-2 py-1 text-xs"
                rows={2}
                placeholder="Reviewer notes"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
              <div className="flex flex-wrap gap-2">
                <button type="button" disabled={busy} className="rounded border border-[var(--line)] px-2 py-1" onClick={() => void review('reject')}>
                  Reject
                </button>
                <button
                  type="button"
                  disabled={busy}
                  className="rounded border border-[var(--line)] px-2 py-1"
                  onClick={() => void review('mark_unidentified')}
                >
                  Mark unidentified
                </button>
                <button
                  type="button"
                  disabled={busy}
                  className="rounded border border-[var(--line)] px-2 py-1"
                  onClick={() => void review('correct_ocr')}
                >
                  Save OCR + retry
                </button>
                <button
                  type="button"
                  disabled={busy}
                  className="rounded border border-[var(--line)] px-2 py-1"
                  onClick={() => void review('retry_identification')}
                >
                  Retry identification
                </button>
              </div>

              <div>
                <h4 className="font-medium">Review history</h4>
                <ul className="mt-1 max-h-28 overflow-auto text-xs text-[var(--muted)]">
                  {reviews.map((r) => (
                    <li key={r.id}>
                      {r.action}: {r.previous_status} → {r.new_status} {r.notes ? `(${r.notes})` : ''}
                    </li>
                  ))}
                  {reviews.length === 0 && <li>No reviews yet</li>}
                </ul>
              </div>
            </div>
          )}
        </section>
      </div>
    </PageShell>
  )
}
