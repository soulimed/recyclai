const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

const STORAGE_KEY = 'recyclai.auth'

function authHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra || {})
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw) as { accessToken?: string }
      if (parsed.accessToken) headers.set('Authorization', `Bearer ${parsed.accessToken}`)
    }
  } catch {
    /* ignore */
  }
  if (!headers.has('Content-Type') && !(extra instanceof Headers && extra.has('Content-Type'))) {
    // leave Content-Type unset for FormData
  }
  return headers
}

export type Analysis = {
  id: string
  project_id: string
  title: string
  status: string
  input_type: string
  notes: string | null
  file_count: number
  created_at: string
  updated_at: string
}

export type ExtractedMetadata = {
  id: string
  extractor: string
  page_count?: number | null
  row_count?: number | null
  column_count?: number | null
  image_width?: number | null
  image_height?: number | null
  text_preview?: string | null
  ocr_required: boolean
  normalized_reference?: string | null
  extra?: Record<string, unknown> | null
}

export type UploadedFile = {
  id: string
  analysis_id: string
  original_filename: string
  sanitized_filename: string
  content_type: string
  detected_content_type: string
  size_bytes: number
  sha256: string
  file_kind: string
  status: string
  error_message?: string | null
  duplicate_of_id?: string | null
  created_at: string
  updated_at: string
  extracted_metadata?: ExtractedMetadata | null
}

async function parseError(response: Response): Promise<string> {
  try {
    const body = await response.json()
    if (response.status === 401) return 'Session expired — please sign in again'
    if (response.status === 403) return 'Forbidden for your role'
    return body.detail ?? response.statusText
  } catch {
    return response.statusText
  }
}

export async function fetchHealth(): Promise<{ status: string; service?: string }> {
  const response = await fetch(`${API_BASE}/health`)
  if (!response.ok) {
    throw new Error(`Health check failed: ${response.status}`)
  }
  return response.json()
}

export async function createAnalysis(payload: {
  title: string
  input_type?: string
  notes?: string
}): Promise<Analysis> {
  const response = await fetch(`${API_BASE}/api/v1/analyses`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    throw new Error(await parseError(response))
  }
  return response.json()
}

export async function getAnalysis(analysisId: string): Promise<Analysis> {
  const response = await fetch(`${API_BASE}/api/v1/analyses/${analysisId}`, {
    headers: authHeaders(),
  })
  if (!response.ok) {
    throw new Error(await parseError(response))
  }
  return response.json()
}

export async function listAnalysisFiles(analysisId: string): Promise<UploadedFile[]> {
  const response = await fetch(`${API_BASE}/api/v1/analyses/${analysisId}/files`, {
    headers: authHeaders(),
  })
  if (!response.ok) {
    throw new Error(await parseError(response))
  }
  return response.json()
}

export async function uploadFile(
  analysisId: string,
  file: File,
  onProgress?: (pct: number) => void,
): Promise<UploadedFile> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${API_BASE}/api/v1/uploads`)
    xhr.responseType = 'json'
    try {
      const raw = localStorage.getItem(STORAGE_KEY)
      if (raw) {
        const parsed = JSON.parse(raw) as { accessToken?: string }
        if (parsed.accessToken) xhr.setRequestHeader('Authorization', `Bearer ${parsed.accessToken}`)
      }
    } catch {
      /* ignore */
    }
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100))
      }
    }
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(xhr.response as UploadedFile)
      } else {
        const detail =
          typeof xhr.response === 'object' && xhr.response?.detail
            ? xhr.response.detail
            : xhr.statusText
        reject(new Error(detail))
      }
    }
    xhr.onerror = () => reject(new Error('Network error during upload'))
    const form = new FormData()
    form.append('analysis_id', analysisId)
    form.append('file', file)
    xhr.send(form)
  })
}

export async function uploadComponentReference(
  analysisId: string,
  reference: string,
): Promise<UploadedFile> {
  const response = await fetch(`${API_BASE}/api/v1/uploads/component-reference`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ analysis_id: analysisId, reference }),
  })
  if (!response.ok) {
    throw new Error(await parseError(response))
  }
  return response.json()
}

export async function deleteUpload(fileId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/api/v1/uploads/${fileId}`, {
    method: 'DELETE',
    headers: authHeaders(),
  })
  if (!response.ok) {
    throw new Error(await parseError(response))
  }
}

/** Authenticated fetch helper for page modules. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const url = path.startsWith('http') ? path : `${API_BASE}${path}`
  const headers = authHeaders(init.headers)
  // Avoid forcing JSON content-type on FormData uploads
  if (init.body instanceof FormData) {
    headers.delete('Content-Type')
  }
  return fetch(url, { ...init, headers })
}

export { API_BASE, authHeaders }
