import { useEffect, useState } from 'react'

import { createAnalysis } from '../api/client'

import { PageShell } from '../components/PageShell'
import { UploadPanel } from '../components/UploadPanel'

export function ImageUploadPage() {
  const [analysisId, setAnalysisId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    void createAnalysis({ title: 'PCB image upload', input_type: 'pcb_image' })
      .then((analysis) => setAnalysisId(analysis.id))
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : 'Could not prepare analysis'),
      )
  }, [])

  return (
    <PageShell
      title="Image Upload"
      description="Upload PCB images (.png, .jpg, .jpeg, .webp) for later computer-vision analysis."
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
          accept=".png,.jpg,.jpeg,.webp"
          title="PCB images"
          allowComponentReference={false}
        />
      )}
    </PageShell>
  )
}
