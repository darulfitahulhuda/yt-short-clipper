import { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Save, Sparkles, Cpu, FolderOutput, Image, Share2, Info, Type, MessageSquareText, CheckCircle2, XCircle, LoaderCircle, Highlighter, ZoomIn, Globe, Camera, Video } from 'lucide-react'
import AIApiSettings from './settings/AIApiSettings'
import PerformanceSettings from './settings/PerformanceSettings'
import OutputSettings from './settings/OutputSettings'
import WatermarkSettings from './settings/WatermarkSettings'
import SocialApiSettings from './settings/SocialApiSettings'
import AboutSettings from './settings/AboutSettings'
import HookStyleSettings from './settings/HookStyleSettings'
import CaptionStyleSettings from './settings/CaptionStyleSettings'
import KeywordHighlightSettings from './settings/KeywordHighlightSettings'
import KeywordZoomSettings from './settings/KeywordZoomSettings'
import AutoSEOSettings from './settings/AutoSEOSettings'
import CreditWatermarkSettings from './settings/CreditWatermarkSettings'
import FacebookAPISettings from './settings/FacebookAPISettings'
import YouTubeAPISettings from './settings/YouTubeAPISettings'
import api from '../services/api'

const SIDEBAR_ITEMS = [
  { id: 'ai-api', label: 'AI API Settings', icon: Sparkles },
  { id: 'performance', label: 'Performance', icon: Cpu },
  { id: 'output', label: 'Output', icon: FolderOutput },
  { id: 'watermark', label: 'Watermark', icon: Image },
  { id: 'hook-style', label: 'Hook Style', icon: Type },
  { id: 'caption-style', label: 'Caption Style', icon: MessageSquareText },
  { id: 'keyword-highlight', label: 'Keyword Highlight', icon: Highlighter },
  { id: 'keyword-zoom', label: 'Keyword Zoom', icon: ZoomIn },
  { id: 'auto-seo', label: 'Auto-SEO', icon: Globe },
  { id: 'credit-watermark', label: 'Credit Watermark', icon: Camera },
  { id: 'facebook-api', label: 'Facebook API', icon: Share2 },
  { id: 'youtube-api', label: 'YouTube API', icon: Video },
  { id: 'repliz', label: 'Repliz & Social', icon: Share2 },
  { id: 'about', label: 'About', icon: Info },
]

export default function SettingsPage() {
  const navigate = useNavigate()
  const [activeTab, setActiveTab] = useState('ai-api')
  const [serverConfig, setServerConfig] = useState(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [toast, setToast] = useState(null)

  useEffect(() => {
    api.getSettings()
      .then(({ data }) => setServerConfig(data.settings || {}))
      .catch(() => setServerConfig({}))
      .finally(() => setLoading(false))
  }, [])

  const notify = useCallback((msg, type = 'success') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 3500)
  }, [])

  const handleSave = useCallback(async (sectionKey, sectionData) => {
    setSaving(true)
    try {
      await api.saveSettings({ [sectionKey]: sectionData })
      notify('Settings saved successfully', 'success')
    } catch {
      notify('Failed to save settings', 'error')
    } finally {
      setSaving(false)
    }
  }, [notify])

  function renderTab() {
    if (loading) {
      return (
        <div className="flex items-center justify-center h-64">
          <LoaderCircle size={20} className="animate-spin text-zinc-500" />
          <span className="ml-2 text-sm text-zinc-500">Loading settings...</span>
        </div>
      )
    }
    switch (activeTab) {
      case 'ai-api': return <AIApiSettings onSave={(d) => handleSave('ai_providers', d)} saving={saving} initialData={serverConfig?.ai_providers} />
      case 'performance': return <PerformanceSettings onSave={(d) => handleSave('gpu_acceleration', d)} saving={saving} initialData={serverConfig?.gpu_acceleration} />
      case 'output': return <OutputSettings onSave={(d) => handleSave('output_settings', d)} saving={saving} initialData={serverConfig} />
      case 'watermark': return <WatermarkSettings onSave={(d) => handleSave('watermark', d)} saving={saving} initialData={serverConfig?.watermark} />
      case 'hook-style': return <HookStyleSettings onSave={(d) => handleSave('hook_style', d)} saving={saving} initialData={serverConfig?.hook_style} />
      case 'caption-style': return <CaptionStyleSettings onSave={(d) => handleSave('caption_style', d)} saving={saving} initialData={serverConfig?.caption_style} />
      case 'keyword-highlight': return <KeywordHighlightSettings onSave={(d) => handleSave('keyword_highlight', d)} saving={saving} initialData={serverConfig?.keyword_highlight} />
      case 'keyword-zoom': return <KeywordZoomSettings onSave={(d) => handleSave('keyword_zoom', d)} saving={saving} initialData={serverConfig?.keyword_zoom} />
      case 'auto-seo': return <AutoSEOSettings onSave={(d) => handleSave('auto_seo', d)} saving={saving} initialData={serverConfig?.auto_seo} />
      case 'credit-watermark': return <CreditWatermarkSettings onSave={(d) => handleSave('credit_watermark', d)} saving={saving} initialData={serverConfig?.credit_watermark} />
      case 'facebook-api': return <FacebookAPISettings onSave={(d) => handleSave('facebook_api', d)} saving={saving} initialData={serverConfig?.facebook_api} />
      case 'youtube-api': return <YouTubeAPISettings onSave={(d) => handleSave('youtube', d)} saving={saving} initialData={serverConfig?.youtube} />
      case 'repliz': return <SocialApiSettings onSave={(d) => handleSave('repliz', d)} saving={saving} initialData={serverConfig?.repliz} />
      case 'about': return <AboutSettings />
      default: return null
    }
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      <header className="flex items-center justify-between px-4 sm:px-6 py-3 border-b border-zinc-800 shrink-0">
        <div className="flex items-center gap-3">
          <button type="button" onClick={() => navigate('/')} className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"><ArrowLeft size={20} /></button>
          <h1 className="text-lg font-bold text-white">Settings</h1>
        </div>
      </header>
      <div className="flex flex-1 overflow-hidden relative">
        <aside className="w-56 shrink-0 border-r border-zinc-800 overflow-y-auto bg-zinc-900/50">
          <nav className="p-3 space-y-1">
            {SIDEBAR_ITEMS.map((item) => {
              const Icon = item.icon
              return (
                <button key={item.id} type="button" onClick={() => setActiveTab(item.id)}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium text-left transition-colors ${
                    activeTab === item.id ? 'bg-indigo-600/20 text-indigo-400 border border-indigo-600/30' : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/60'
                  }`}>
                  <Icon size={15} /> {item.label}
                </button>
              )
            })}
          </nav>
        </aside>
        <main className="flex-1 overflow-y-auto p-5 sm:p-6"><div className="max-w-2xl">{renderTab()}</div></main>
        {toast && (
          <div className={`fixed top-4 right-4 z-50 flex items-center gap-2 px-4 py-3 rounded-xl shadow-lg text-sm font-medium transition-all ${
            toast.type === 'success' ? 'bg-emerald-800 text-emerald-100 border border-emerald-700' : 'bg-red-800 text-red-100 border border-red-700'
          }`}>
            {toast.type === 'success' ? <CheckCircle2 size={16} /> : <XCircle size={16} />}
            {toast.msg}
          </div>
        )}
      </div>
    </div>
  )
}
