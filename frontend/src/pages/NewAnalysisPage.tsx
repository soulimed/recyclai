import { useState } from 'react'

import { createAnalysis, type Analysis, type UploadedFile } from '../api/client'

import { PageShell } from '../components/PageShell'
import { UploadPanel } from '../components/UploadPanel'

export function NewAnalysisPage() {
  const [title, setTitle] = useState('New DEEE analysis')
  const [notes, setNotes] = useState('')
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [fileCount, setFileCount] = useState(0)

  const handleCreate = async () => {
    setBusy(true)
    setError(null)
    try {
      const created = await createAnalysis({
        title,
        input_type: 'mixed',
        notes: notes || undefined,
      })
      setAnalysis(created)
      setFileCount(0)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create analysis')
    } finally {
      setBusy(false)
    }
  }

  const handleFilesChanged = (files: UploadedFile[]) => {
    setFileCount(files.length)
  }

  return (
    <PageShell
      title="New Analysis"
      description="Create an analysis, then attach PDF datasheets, BOM files, PCB images, and component references."
    >
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-sm">
            <span className="text-[var(--muted)]">Title</span>
            <input
              className="mt-1 w-full rounded-md border border-[var(--line)] px-3 py-2"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              disabled={!!analysis || busy}
            />
          </label>
          <label className="block text-sm">
            <span className="text-[var(--muted)]">Notes</span>
            <input
              className="mt-1 w-full rounded-md border border-[var(--line)] px-3 py-2"
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              disabled={!!analysis || busy}
            />
          </label>
        </div>

        {!analysis ? (
          <button
            type="button"
            onClick={() => void handleCreate()}
            disabled={busy || !title.trim()}
            className="rounded-md bg-[var(--brand)] px-4 py-2 text-sm font-medium text-white hover:bg-[var(--brand-dark)] disabled:opacity-60"
          >
            {busy ? 'Creating…' : 'Create analysis'}
          </button>
        ) : (
          <div className="rounded-md border border-teal-200 bg-teal-50 px-3 py-2 text-sm text-teal-900">
            Analysis <strong>{analysis.id}</strong> ready — {fileCount} file(s) attached.
          </div>
        )}

        {error && (
          <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </p>
        )}

        {analysis && (
          <UploadPanel analysisId={analysis.id} onChange={handleFilesChanged} />
        )}
      </div>
    </PageShell>
  )
}
