import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import DashboardPage from './components/DashboardPage'
import SessionBrowserPage from './components/SessionBrowserPage'
import HighlightSelectionPage from './components/HighlightSelectionPage'
import ProcessingPage from './components/ProcessingPage'
import ResultsPage from './components/ResultsPage'
import VideoStudioEditor from './components/VideoStudioEditor'
import SettingsPage from './components/SettingsPage'
import ManualClipPage from './components/ManualClipPage'
import NotFoundPage from './components/NotFoundPage'
import { RenderProvider } from './contexts/RenderContext'
import RenderProgressToast from './components/RenderProgressToast'

export default function App() {
  return (
    <BrowserRouter>
      <RenderProvider>
        <Routes>
        <Route path="/" element={<DashboardPage />} />

        <Route path="/dashboard" element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="analyze" element={<ProcessingPage />} />
          <Route path="library" element={<SessionBrowserPage />} />
          <Route path="studio/:taskId/selection" element={<HighlightSelectionPage />} />
          <Route path="studio/:taskId/processing" element={<ProcessingPage />} />
          <Route path="studio/:taskId/results" element={<ResultsPage />} />
          <Route path="studio/:sessionId/edit/:clipId" element={<VideoStudioEditor />} />
          <Route path="studio/:sessionId/edit" element={<VideoStudioEditor />} />
        </Route>

        <Route path="/settings/manual" element={<ManualClipPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
      <RenderProgressToast />
    </RenderProvider>
    </BrowserRouter>
  )
}
