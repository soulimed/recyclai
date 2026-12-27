import { useEffect, useState } from 'react'

import { createAnalysis } from '../api/client'

import { PageShell } from '../components/PageShell'
import { UploadPanel } from '../components/UploadPanel'

export function ComponentSearchPage() {
  const [analysisId, setAnalysisId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    void createAnalysis({ title: 'Component reference', input_type: 'component_ref' })
      .then((analysis) => setAnalysisId(analysis.id))
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : 'Could not prepare analysis'),
      )
  }, [])

  return (
    <PageShell
      title="Component Reference Search"
      description="Submit manufacturer part numbers or markings. Values are normalized and stored with the analysis."
    >
      {error && (
        <p className="mb-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      )}
      {!analysisId && !error && <p className="text-sm text-[var(--muted)]">Preparing analysis…</p>}
      {analysisId && (
        <UploadPanel
          analysisId={analysisId}
          accept=".txt"
          title="Component references"
          allowComponentReference
        />
      )}
    </PageShell>
  )
}
