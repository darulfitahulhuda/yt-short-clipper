import { BrowserRouter, Routes, Route } from 'react-router-dom'
import DashboardPage from './components/DashboardPage'
import HighlightSelectionPage from './components/HighlightSelectionPage'
import SettingsPage from './components/SettingsPage'
import AdvancedToolsPage from './components/AdvancedToolsPage'
import ManualClipPage from './components/ManualClipPage'
import ProcessingPage from './components/ProcessingPage'
import ResultsPage from './components/ResultsPage'
import SessionBrowserPage from './components/SessionBrowserPage'
import ContactPage from './components/ContactPage'
import StatusPage from './components/StatusPage'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/select-highlights" element={<HighlightSelectionPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/advanced-tools" element={<AdvancedToolsPage />} />
        <Route path="/manual-clip" element={<ManualClipPage />} />
        <Route path="/processing" element={<ProcessingPage />} />
        <Route path="/results" element={<ResultsPage />} />
        <Route path="/session-browser" element={<SessionBrowserPage />} />
        <Route path="/contact" element={<ContactPage />} />
        <Route path="/status" element={<StatusPage />} />
      </Routes>
    </BrowserRouter>
  )
}
