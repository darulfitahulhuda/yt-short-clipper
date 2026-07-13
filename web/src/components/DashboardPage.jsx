import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Clapperboard, Settings, Cpu, FolderOpen, Wrench,
  Link, Globe, Hash, Upload, XCircle, CheckCircle,
  LoaderCircle, Play, Scissors, FolderSearch, Monitor,
  Bell, Sparkles, Home,
} from 'lucide-react'
import api from '../services/api'
import { requestNotificationPermission } from '../utils/notifications'

const NAV_BUTTONS = [
  { label: 'Dashboard', icon: Sparkles, path: '/dashboard/analyze' },
  { label: 'Library', icon: FolderOpen, path: '/dashboard/library' },
  { label: 'Settings', icon: Settings, path: '/settings' },
  { label: 'Tools', icon: Wrench, path: '/settings/tools' },
]

export default function DashboardPage() {
  const [url, setUrl] = useState('')
  const [subtitleLang, setSubtitleLang] = useState('id - Indonesian')
  const [clipCount, setClipCount] = useState(10)
  const [error, setError] = useState('')
  const [subtitleOptions, setSubtitleOptions] = useState(null)
  const [subtitleStatus, setSubtitleStatus] = useState('idle') // idle | loading | success | error
  const [subtitleCount, setSubtitleCount] = useState(0)
  const [cookiesFile, setCookiesFile] = useState(null)
  const [cookiesUploading, setCookiesUploading] = useState(false)
  const [cookiesStatus, setCookiesStatus] = useState(null)
  const [cookiesDragOver, setCookiesDragOver] = useState(false)
  const cookiesInputRef = useRef(null)
  const cookiesDropRef = useRef(null)
  const [whisperFallback, setWhisperFallback] = useState(false)
  const [whisperModel, setWhisperModel] = useState('whisper-1')
  const [notifPerm, setNotifPerm] = useState(
    'Notification' in window ? Notification.permission : 'unsupported'
  )
  const whisperModels = ['whisper-1', 'whisper-large-v3-turbo', 'groq/whisper-large-v3-turbo']
  const [thumbnailUrl, setThumbnailUrl] = useState(null)
  const navigate = useNavigate()

  useEffect(() => {
    const trimmed = url.trim()
    const isUrl = trimmed && (trimmed.startsWith('https://') || trimmed.startsWith('http://'))
    if (!isUrl) { setSubtitleOptions(null); setSubtitleStatus('idle'); setSubtitleCount(0); return }
    setSubtitleStatus('loading')
    const timer = setTimeout(async () => {
      try {
        const { data } = await api.getSubtitles(trimmed)
        if (data?.subtitles?.length || data?.automatic_captions?.length) {
          const all = [...(data.subtitles || []), ...(data.automatic_captions || [])]
          const langs = all.map(s => s.lang).filter(Boolean)
          const unique = [...new Set(langs)]
          if (unique.length) { setSubtitleOptions(unique); if (!unique.includes(subtitleLang)) setSubtitleLang(unique[0]) }
          setSubtitleStatus('success')
          setSubtitleCount(all.length)
        } else { setSubtitleStatus('error') }
      } catch { setSubtitleStatus('error') }
    }, 800)
    return () => clearTimeout(timer)
  }, [url])

  useEffect(() => {
    const trimmed = url.trim()
    const match = trimmed.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/)([a-zA-Z0-9_-]{11})/)
    setThumbnailUrl(match ? `https://img.youtube.com/vi/${match[1]}/maxresdefault.jpg` : null)
  }, [url])

  useEffect(() => {
    setCookiesStatus('checking')
    api.getCookiesStatus()
      .then(({ data }) => { if (data.exists) { setCookiesStatus('done'); setCookiesFile('cookies.txt') } else setCookiesStatus(null) })
      .catch(() => setCookiesStatus(null))
  }, [])

  async function handleCookiesUpload(file) {
    if (!file) return
    setCookiesUploading(true); setCookiesStatus('uploading')
    try {
      const formData = new FormData(); formData.append('file', file, file.name)
      const resp = await fetch('http://localhost:8000/api/cookies/upload', { method: 'POST', body: formData })
      if (!resp.ok) { const err = await resp.json().catch(() => ({})); throw new Error(err.detail || `HTTP ${resp.status}`) }
      setCookiesFile(file.name); setCookiesStatus('done')
    } catch (err) { setError(err.message || 'Cookies upload failed'); setCookiesStatus('error') }
    finally { setCookiesUploading(false) }
  }

  function handleCookiesFileSelected(e) { const file = e.target.files?.[0]; if (file) handleCookiesUpload(file); e.target.value = '' }

  function handleCookiesDrop(e) {
    e.preventDefault(); setCookiesDragOver(false)
    const file = e.dataTransfer?.files?.[0]; if (file) handleCookiesUpload(file)
  }

  function handleFindHighlights() {
    if (!url.trim()) { setError('Please enter a YouTube URL'); return }
    setError('')
    const langCode = subtitleLang.split(' - ')[0]
    const langMap = { id: 'id', en: 'en', ms: 'ms', ja: 'ja', ko: 'ko', zh: 'zh' }
    navigate('/dashboard/analyze', {
      state: { url: url.trim(), num_clips: clipCount, subtitle_language: langMap[langCode] || langCode, whisperFallback, whisperModel },
    })
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      {/* ── Navbar ── */}
      <header className="sticky top-0 z-30 bg-zinc-950/80 backdrop-blur-md border-b border-zinc-800/60">
        <div className="max-w-6xl mx-auto flex items-center justify-between px-6 h-16">
          <div className="flex items-center gap-3">
            <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 shadow-lg shadow-indigo-500/20">
              <Clapperboard size={18} className="text-white" />
            </div>
            <div>
              <h1 className="text-sm font-bold text-white leading-tight">YT Short Clipper</h1>
              <p className="text-[10px] text-zinc-500 leading-tight">AI-Powered Shorts Creator</p>
            </div>
          </div>
          <nav className="hidden sm:flex items-center gap-1.5">
            {NAV_BUTTONS.map(btn => (
              <button key={btn.label} type="button" onClick={() => navigate(btn.path)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800/80 text-xs font-medium transition-all">
                <btn.icon size={14} /> {btn.label}
              </button>
            ))}
            {notifPerm !== 'granted' && notifPerm !== 'denied' ? (
              <button type="button" onClick={() => requestNotificationPermission().then(setNotifPerm)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800/80 text-xs font-medium transition-all">
                <Bell size={14} /> Notifications
              </button>
            ) : notifPerm === 'granted' ? (
              <span className="text-[10px] text-emerald-500/50 font-medium px-2">🔔 ON</span>
            ) : null}
          </nav>
        </div>
      </header>

      {/* ── Main ── */}
      <main className="flex-1 px-6 py-8 max-w-6xl mx-auto w-full">
        <div className="grid grid-cols-1 lg:grid-cols-5 gap-8">
          {/* ── Left: Config (60%) ── */}
          <div className="lg:col-span-3 space-y-6">
            <div className="bg-zinc-900/60 border border-zinc-800 rounded-2xl p-6 space-y-6">
              {/* Header */}
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-white">New Analysis</h2>
                  <p className="text-xs text-zinc-500 mt-0.5">Configure your video and let AI find the best moments</p>
                </div>
                <Sparkles size={18} className="text-indigo-400/60" />
              </div>

              <div className="h-px bg-zinc-800/60" />

              {/* URL */}
              <div className="space-y-1.5">
                <label className="flex items-center gap-1.5 text-xs font-medium text-zinc-400">
                  <Link size={12} className="text-zinc-500" />
                  YouTube URL
                </label>
                <input
                  type="text" value={url} onChange={e => setUrl(e.target.value)}
                  placeholder="https://youtube.com/watch?v=..."
                  className="w-full h-11 px-4 rounded-xl bg-zinc-900/80 border border-zinc-800 text-sm text-zinc-200 placeholder-zinc-600 focus:outline-none focus:border-zinc-600 hover:border-zinc-700 transition-colors"
                />
              </div>

              {/* Language + Clip Count */}
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <label className="flex items-center gap-1.5 text-xs font-medium text-zinc-400">
                    <Globe size={12} className="text-zinc-500" />
                    Subtitle Language
                    {subtitleStatus === 'loading' && (
                      <LoaderCircle size={10} className="animate-spin text-indigo-400 ml-0.5" />
                    )}
                    {subtitleStatus === 'success' && (
                      <CheckCircle size={10} className="text-emerald-400 ml-0.5" />
                    )}
                    {subtitleStatus === 'error' && (
                      <XCircle size={10} className="text-amber-400 ml-0.5" />
                    )}
                  </label>
                  <select value={subtitleLang} onChange={e => setSubtitleLang(e.target.value)}
                    className="w-full h-11 px-4 rounded-xl bg-zinc-900/80 border border-zinc-800 text-sm text-zinc-200 focus:outline-none focus:border-zinc-600 hover:border-zinc-700 transition-colors appearance-none">
                    {(subtitleOptions || ['id - Indonesian', 'en - English', 'ms - Malay', 'ja - Japanese', 'ko - Korean', 'zh - Chinese', 'ar - Arabic', 'hi - Hindi']).map(lang => (
                      <option key={lang} value={lang}>{lang}</option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <label className="flex items-center gap-1.5 text-xs font-medium text-zinc-400">
                    <Hash size={12} className="text-zinc-500" />
                    Clip Count
                  </label>
                  <input type="number" min={1} max={20} value={clipCount} onChange={e => setClipCount(Number(e.target.value))}
                    className="w-full h-11 px-4 rounded-xl bg-zinc-900/80 border border-zinc-800 text-sm text-zinc-200 focus:outline-none focus:border-zinc-600 hover:border-zinc-700 transition-colors [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none" />
                </div>
              </div>

              <div className="h-px bg-zinc-800/60" />

              {/* Cookies Dropzone */}
              <div className="space-y-1.5">
                <label className="flex items-center gap-1.5 text-xs font-medium text-zinc-400">
                  <Upload size={12} className="text-zinc-500" />
                  YouTube Cookies
                </label>
                <div
                  ref={cookiesDropRef}
                  onDragOver={e => { e.preventDefault(); setCookiesDragOver(true) }}
                  onDragLeave={() => setCookiesDragOver(false)}
                  onDrop={handleCookiesDrop}
                  onClick={() => cookiesInputRef.current?.click()}
                  className={`relative flex flex-col items-center justify-center h-24 rounded-xl border-2 border-dashed transition-all cursor-pointer ${
                    cookiesDragOver
                      ? 'border-indigo-500/60 bg-indigo-500/5'
                      : cookiesStatus === 'done'
                        ? 'border-emerald-500/40 bg-emerald-500/5'
                        : 'border-zinc-800 hover:border-zinc-600 bg-zinc-900/40'
                  }`}
                >
                  <input ref={cookiesInputRef} type="file" accept=".txt" className="hidden" onChange={handleCookiesFileSelected} />
                  {cookiesUploading ? (
                    <LoaderCircle size={20} className="animate-spin text-zinc-400" />
                  ) : cookiesStatus === 'done' ? (
                    <div className="flex items-center gap-2">
                      <CheckCircle size={16} className="text-emerald-400" />
                      <span className="text-xs text-emerald-400 font-medium">{cookiesFile}</span>
                    </div>
                  ) : (
                    <div className="flex flex-col items-center gap-1">
                      <Upload size={18} className="text-zinc-600" />
                      <span className="text-[11px] text-zinc-500">
                        {cookiesStatus === 'error' ? 'Upload failed — tap to retry' : 'Drop cookies.txt here or tap to browse'}
                      </span>
                    </div>
                  )}
                </div>
              </div>

              {/* Whisper Fallback */}
              <div className="flex items-center justify-between py-2">
                <label className="flex items-center gap-2 text-xs text-zinc-400 cursor-pointer select-none">
                  <input type="checkbox" checked={whisperFallback} onChange={() => setWhisperFallback(!whisperFallback)}
                    className="rounded border-zinc-700 bg-zinc-800 text-indigo-500 focus:ring-indigo-500 focus:ring-offset-0 accent-indigo-500" />
                  Use Whisper AI transcription
                </label>
                {whisperFallback && (
                  <select value={whisperModel} onChange={e => setWhisperModel(e.target.value)}
                    className="w-44 h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-xs text-zinc-200 focus:outline-none focus:border-zinc-500 appearance-none">
                    {whisperModels.map(m => <option key={m} value={m}>{m}</option>)}
                  </select>
                )}
              </div>

              {/* Error */}
              {error && (
                <div className="flex items-center gap-2 text-xs text-red-400 bg-red-500/5 border border-red-500/10 rounded-xl px-4 py-3">
                  <XCircle size={14} className="shrink-0" />
                  {error}
                </div>
              )}

              {/* CTA */}
              <button type="button" onClick={handleFindHighlights}
                className="relative w-full h-12 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white text-sm font-bold flex items-center justify-center gap-2 transition-all shadow-lg shadow-indigo-600/25 hover:shadow-indigo-500/40 overflow-hidden group">
                <div className="absolute inset-0 bg-white/0 group-hover:bg-white/5 transition-colors" />
                <Play size={16} />
                Find Highlights
              </button>
            </div>

            {/* Secondary links */}
            <div className="flex items-center gap-6 px-1">
              <button type="button" onClick={() => navigate('/dashboard/library')}
                className="inline-flex items-center gap-1.5 text-xs text-zinc-500 hover:text-blue-400 transition-colors">
                <FolderSearch size={12} /> Browse Sessions
              </button>
              <button type="button" onClick={() => navigate('/settings/manual')}
                className="inline-flex items-center gap-1.5 text-xs text-zinc-500 hover:text-emerald-400 transition-colors">
                <Scissors size={12} /> Manual Clip
              </button>
              <button type="button" onClick={() => navigate('/settings/tools')}
                className="inline-flex items-center gap-1.5 text-xs text-zinc-500 hover:text-purple-400 transition-colors">
                <Wrench size={12} /> Advanced Tools
              </button>
            </div>
          </div>

          {/* ── Right: Preview (40%) ── */}
          <div className="lg:col-span-2">
            <div className="bg-zinc-900/60 border border-zinc-800 rounded-2xl overflow-hidden">
              {/* Preview header */}
              <div className="px-5 py-4 border-b border-zinc-800/60">
                <h3 className="text-xs font-semibold text-zinc-300">Preview</h3>
              </div>
              {/* Thumbnail */}
              <div className="aspect-[16/9] bg-zinc-900 flex items-center justify-center overflow-hidden">
                {thumbnailUrl ? (
                  <img src={thumbnailUrl} alt="Video thumbnail" className="w-full h-full object-cover"
                    onError={() => setThumbnailUrl(null)} />
                ) : (
                  <div className="flex flex-col items-center gap-2 text-zinc-600">
                    <Monitor size={36} className="opacity-40" />
                    <p className="text-xs text-zinc-700">Enter a URL to preview</p>
                  </div>
                )}
              </div>
              {/* Meta info */}
              <div className="px-5 py-4 space-y-2.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-zinc-500">Clips to extract</span>
                  <span className="text-zinc-300 font-medium">{clipCount}</span>
                </div>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-zinc-500">Language</span>
                  <span className="text-zinc-300 font-medium">{subtitleLang}</span>
                </div>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-zinc-500">Subtitle</span>
                  <span className="text-zinc-300 font-medium">
                    {subtitleStatus === 'loading'
                      ? <span className="inline-flex items-center gap-1 text-indigo-400"><LoaderCircle size={10} className="animate-spin" /> Checking...</span>
                      : subtitleStatus === 'success'
                      ? <span className="text-emerald-400">{subtitleCount} available</span>
                      : subtitleStatus === 'error'
                      ? <span className="text-amber-400">Unavailable</span>
                      : '—'}
                  </span>
                </div>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-zinc-500">Cookies</span>
                  <span className={`font-medium ${cookiesStatus === 'done' ? 'text-emerald-400' : 'text-zinc-500'}`}>
                    {cookiesStatus === 'done' ? 'Loaded' : cookiesStatus === 'error' ? 'Failed' : 'Not set'}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </main>

      {/* ── Footer ── */}
      <footer className="border-t border-zinc-800/50 px-6 py-4">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <p className="text-[11px] text-zinc-600">© 2026 YT Short Clipper</p>
          <div className="flex items-center gap-4">
            <a href="#github" className="text-[11px] text-zinc-600 hover:text-zinc-400 transition-colors">GitHub</a>
            <a href="#api-key" className="text-[11px] text-zinc-600 hover:text-zinc-400 transition-colors">API Key</a>
          </div>
        </div>
      </footer>
    </div>
  )
}
