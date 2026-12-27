import { PageShell } from '../components/PageShell'

export function ResultsPage() {
  return (
    <PageShell
      title="Analysis Results"
      description="Component-level and board-level results with evidence and confidence."
    />
  )
}

export function PcbViewerPage() {
  return (
    <PageShell
      title="PCB Detection Viewer"
      description="Inspect detections, bounding boxes, OCR markings, and confidence scores."
    />
  )
}

export function SettingsPage() {
  return (
    <PageShell
      title="Settings"
      description="Environment, LLM provider, and integration configuration."
    />
  )
}
