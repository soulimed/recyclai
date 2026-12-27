import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import { AuthProvider } from './auth/AuthContext'
import { ProtectedRoute } from './auth/ProtectedRoute'
import { Layout } from './components/Layout'
import { AssistantPage } from './pages/AssistantPage'
import { BomAnalysisPage } from './pages/BomAnalysisPage'
import { BomUploadPage } from './pages/BomUploadPage'
import { ComponentDetailPage } from './pages/ComponentDetailPage'
import { ComponentSearchPage } from './pages/ComponentSearchPage'
import { ComponentsPage } from './pages/ComponentsPage'
import { Dashboard } from './pages/Dashboard'
import { ImageUploadPage } from './pages/ImageUploadPage'
import { KnowledgePage } from './pages/KnowledgePage'
import { LoginPage } from './pages/LoginPage'
import { MaterialAnalysisPage } from './pages/MaterialAnalysisPage'
import { MaterialDetailPage } from './pages/MaterialDetailPage'
import { NewAnalysisPage } from './pages/NewAnalysisPage'
import { PcbVisionPage } from './pages/PcbVisionPage'
import { ReportsPage } from './pages/ReportsPage'
import { VisualBomPage } from './pages/VisualBomPage'
import { PcbViewerPage } from './pages/PcbViewerPage'
import { ResultsPage } from './pages/ResultsPage'
import { SettingsPage } from './pages/SettingsPage'

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<ProtectedRoute />}>
            <Route element={<Layout />}>
              <Route index element={<Dashboard />} />
              <Route path="analysis/new" element={<NewAnalysisPage />} />
              <Route path="upload/image" element={<ImageUploadPage />} />
              <Route path="upload/bom" element={<BomUploadPage />} />
              <Route path="bom" element={<BomAnalysisPage />} />
              <Route path="bom/:analysisId" element={<BomAnalysisPage />} />
              <Route path="components/search" element={<ComponentSearchPage />} />

              <Route path="components" element={<ComponentsPage />} />
              <Route path="components/:componentId" element={<ComponentDetailPage />} />
              <Route path="analysis/results" element={<ResultsPage />} />
              <Route path="viewer/pcb" element={<PcbViewerPage />} />
              <Route path="vision" element={<PcbVisionPage />} />
              <Route path="vision/bom/:visualBomId" element={<VisualBomPage />} />

              <Route path="materials" element={<MaterialAnalysisPage />} />
              <Route path="reports" element={<ReportsPage />} />
              <Route path="assistant" element={<AssistantPage />} />
              <Route path="knowledge" element={<KnowledgePage />} />
              <Route path="knowledge/:materialId" element={<MaterialDetailPage />} />
              <Route path="settings" element={<SettingsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
