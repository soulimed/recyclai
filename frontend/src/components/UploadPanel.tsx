import { useCallback, useEffect, useState } from 'react'

import {
  deleteUpload,
  listAnalysisFiles,
  uploadComponentReference,
  uploadFile,
  type UploadedFile,
} from '../api/client'

type UploadPanelProps = {
  analysisId: string
  accept?: string
  title?: string
  allowComponentReference?: boolean
  onChange?: (files: UploadedFile[]) => void
}

export function UploadPanel({
  analysisId,
  accept = '.pdf,.xlsx,.csv,.png,.jpg,.jpeg,.webp,.txt',
  title = 'Upload files',
  allowComponentReference = true,
  onChange,
}: UploadPanelProps) {
  const [files, setFiles] = useState<UploadedFile[]>([])
  const [progress, setProgress] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [reference, setReference] = useState('')
  const [selected, setSelected] = useState<UploadedFile | null>(null)

  const refresh = useCallback(async () => {
    const listed = await listAnalysisFiles(analysisId)
    setFiles(listed)
    onChange?.(listed)
  }, [analysisId, onChange])

  useEffect(() => {
    void refresh().catch((err: unknown) =>
      setError(err instanceof Error ? err.message : 'Failed to load files'),
    )
  }, [refresh])

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList?.length) return
    setError(null)
    setBusy(true)
    try {
      for (const file of Array.from(fileList)) {
        setProgress(0)
        await uploadFile(analysisId, file, setProgress)
      }
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed')
    } finally {
      setBusy(false)
      setProgress(null)
    }
  }

  const handleReference = async () => {
    if (!reference.trim()) {
      setError('Enter a component reference.')
      return
    }
    setError(null)
    setBusy(true)
    try {
      await uploadComponentReference(analysisId, reference)
      setReference('')
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reference ingest failed')
    } finally {
      setBusy(false)
    }
  }

  const handleDelete = async (fileId: string) => {
    setBusy(true)
    setError(null)
    try {
      await deleteUpload(fileId)
      if (selected?.id === fileId) setSelected(null)
      await refresh()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-sm font-semibold text-[var(--ink)]">{title}</h3>
        <p className="mt-1 text-xs text-[var(--muted)]">
          PDF, Excel/CSV BOM, PCB images, or component references. Max size from server config.
        </p>
        <label className="mt-4 flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-[var(--line)] bg-slate-50 px-4 py-8 text-sm text-[var(--muted)] hover:bg-slate-100">
          <span>{busy ? 'Uploading…' : 'Choose files or drop here'}</span>
          <input
            type="file"
            className="hidden"
            accept={accept}
            multiple
            disabled={busy}
            onChange={(event) => void handleFiles(event.target.files)}
          />
        </label>
        {progress !== null && (
          <div className="mt-3">
            <div className="h-2 overflow-hidden rounded bg-slate-200">
              <div className="h-full bg-[var(--brand)] transition-all" style={{ width: `${progress}%` }} />
            </div>
            <p className="mt-1 text-xs text-[var(--muted)]">{progress}%</p>
          </div>
        )}
      </div>

      {allowComponentReference && (
        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            value={reference}
            onChange={(event) => setReference(event.target.value)}
            placeholder="Component reference (e.g. STM32F103C8T6)"
            className="flex-1 rounded-md border border-[var(--line)] px-3 py-2 text-sm"
            disabled={busy}
          />
          <button
            type="button"
            onClick={() => void handleReference()}
            disabled={busy}
            className="rounded-md bg-[var(--brand)] px-4 py-2 text-sm font-medium text-white hover:bg-[var(--brand-dark)] disabled:opacity-60"
          >
            Add reference
          </button>
        </div>
      )}

      {error && (
        <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      )}

      <div className="overflow-hidden rounded-lg border border-[var(--line)]">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-[var(--muted)]">
            <tr>
              <th className="px-3 py-2">File</th>
              <th className="px-3 py-2">Kind</th>
              <th className="px-3 py-2">Status</th>
              <th className="px-3 py-2">Size</th>
              <th className="px-3 py-2" />
            </tr>
          </thead>
          <tbody>
            {files.length === 0 && (
              <tr>
                <td colSpan={5} className="px-3 py-4 text-[var(--muted)]">
                  No files yet. Create uploads to see status and metadata.
                </td>
              </tr>
            )}
            {files.map((file) => (
              <tr key={file.id} className="border-t border-[var(--line)]">
                <td className="px-3 py-2">
                  <button
                    type="button"
                    className="text-left font-medium text-[var(--brand-dark)] hover:underline"
                    onClick={() => setSelected(file)}
                  >
                    {file.original_filename}
                  </button>
                </td>
                <td className="px-3 py-2 text-[var(--muted)]">{file.file_kind}</td>
                <td className="px-3 py-2">
                  <span
                    className={
                      file.status === 'failed'
                        ? 'text-red-600'
                        : file.status === 'duplicate'
                          ? 'text-amber-600'
                          : 'text-teal-700'
                    }
                  >
                    {file.status}
                  </span>
                </td>
                <td className="px-3 py-2 text-[var(--muted)]">{file.size_bytes} B</td>
                <td className="px-3 py-2 text-right">
                  <button
                    type="button"
                    className="text-xs text-red-600 hover:underline"
                    onClick={() => void handleDelete(file.id)}
                    disabled={busy}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selected && (
        <div className="rounded-lg border border-[var(--line)] bg-slate-50 p-4 text-sm">
          <h4 className="font-semibold text-[var(--ink)]">File metadata</h4>
          <dl className="mt-3 grid gap-2 sm:grid-cols-2">
            <div>
              <dt className="text-xs text-[var(--muted)]">Detected MIME</dt>
              <dd>{selected.detected_content_type}</dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--muted)]">SHA-256</dt>
              <dd className="break-all font-mono text-xs">{selected.sha256}</dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--muted)]">OCR required</dt>
              <dd>{selected.extracted_metadata?.ocr_required ? 'Yes' : 'No'}</dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--muted)]">Extractor</dt>
              <dd>{selected.extracted_metadata?.extractor ?? '—'}</dd>
            </div>
          </dl>
          {selected.error_message && (
            <p className="mt-3 text-red-700">{selected.error_message}</p>
          )}
          {selected.extracted_metadata?.text_preview && (
            <pre className="mt-3 max-h-48 overflow-auto rounded bg-white p-3 text-xs text-[var(--ink)]">
              {selected.extracted_metadata.text_preview}
            </pre>
          )}
          {selected.extracted_metadata?.normalized_reference && (
            <p className="mt-2 text-xs">
              Normalized: <strong>{selected.extracted_metadata.normalized_reference}</strong>
            </p>
          )}
        </div>
      )}
    </div>
  )
}
