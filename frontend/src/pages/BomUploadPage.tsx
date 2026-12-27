import { useEffect, useState } from 'react'

import { createAnalysis } from '../api/client'

import { PageShell } from '../components/PageShell'
import { UploadPanel } from '../components/UploadPanel'

export function BomUploadPage() {
  const [analysisId, setAnalysisId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    void createAnalysis({ title: 'BOM upload', input_type: 'bom' })
      .then((analysis) => setAnalysisId(analysis.id))
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : 'Could not prepare analysis'),
      )
  }, [])

  return (
    <PageShell
      title="BOM Upload"
      description="Upload Excel (.xlsx) or CSV bills of materials for component inventory ingestion."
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
          accept=".xlsx,.csv"
          title="BOM files"
          allowComponentReference={false}
        />
      )}
    </PageShell>
  )
}
