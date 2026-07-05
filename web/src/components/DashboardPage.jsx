import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Clapperboard,
  Settings,
  Cpu,
  FolderOpen,
  Wrench,
  ClipboardPaste,
  Monitor,
  CheckCircle,
  Upload,
  Play,
  Scissors,
  FolderSearch,
  Star,
  KeyRound,
  Smartphone,
} from 'lucide-react'

const NAV_BUTTONS = [
  { label: 'Settings', icon: Settings, path: '/settings' },
  { label: 'API', icon: Cpu, path: '/status' },
  { label: 'Library', icon: FolderOpen, path: '/session-browser' },
  { label: 'Tools', icon: Wrench, path: '/advanced-tools' },
]

const SUBTITLE_LANGUAGES = [
  'id - Indonesian',
  'en - English',
  'ms - Malay',
  'ja - Japanese',
  'ko - Korean',
  'zh - Chinese',
  'ar - Arabic',
  'hi - Hindi',
]

export default function DashboardPage() {
  const [url, setUrl] = useState('')
  const [subtitleLang, setSubtitleLang] = useState('id - Indonesian')
  const [clipCount, setClipCount] = useState(5)
  const navigate = useNavigate()

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      {/* ── Top Navbar ── */}
      <header className="flex items-center justify-between px-4 sm:px-6 lg:px-8 py-4 border-b border-zinc-800">
        <div className="flex items-center gap-3">
          <div className="flex items-center justify-center w-10 h-10 rounded-lg bg-indigo-600/20 text-indigo-400">
            <Clapperboard size={22} />
          </div>
          <div>
            <h1 className="text-lg font-bold text-white leading-tight">YT Short Clipper</h1>
            <p className="text-[11px] text-zinc-500 leading-tight">
              Turn long YouTube videos into viral shorts — Powered by AI
            </p>
          </div>
        </div>

        <nav className="hidden sm:flex items-center gap-2">
          {NAV_BUTTONS.map((btn) => (
            <button
              key={btn.label}
              type="button"
              onClick={() => navigate(btn.path)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full bg-zinc-800/80 hover:bg-zinc-700 text-zinc-300 hover:text-white text-xs font-medium transition-colors"
            >
              <btn.icon size={15} />
              {btn.label}
            </button>
          ))}
        </nav>
      </header>

      {/* ── Main Content ── */}
      <main className="flex-1 px-4 sm:px-6 lg:px-8 py-5 max-w-5xl mx-auto w-full">
        {/* Two-column layout on md+ */}
        <div className="grid grid-cols-1 md:grid-cols-5 gap-6 mb-5">
          {/* ── Left Column: Form Inputs (3/5) ── */}
          <div className="md:col-span-3 space-y-5">
            {/* YouTube URL */}
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1.5">YouTube URL</label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="Paste YouTube link..."
                  className="flex-1 h-10 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                />
                <button
                  type="button"
                  className="inline-flex items-center gap-1.5 px-3 h-10 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white text-xs font-medium transition-colors"
                >
                  <ClipboardPaste size={14} />
                  Paste
                </button>
              </div>
            </div>

            {/* Subtitle Language */}
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1.5">Subtitle Language</label>
              <select
                value={subtitleLang}
                onChange={(e) => setSubtitleLang(e.target.value)}
                className="w-full h-10 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent appearance-none"
              >
                {SUBTITLE_LANGUAGES.map((lang) => (
                  <option key={lang} value={lang}>
                    {lang}
                  </option>
                ))}
              </select>
            </div>

            {/* Clip Count */}
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1.5">Clip Count</label>
              <div className="flex items-center gap-3">
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={clipCount}
                  onChange={(e) => setClipCount(Number(e.target.value))}
                  className="w-16 h-10 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 text-center focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
                />
                <span className="text-xs text-zinc-500">(1-10)</span>
              </div>
            </div>
          </div>

          {/* ── Right Column: Video Preview (2/5) ── */}
          <div className="md:col-span-2">
            <label className="block text-xs font-bold text-zinc-300 mb-1.5">Preview</label>
            <div className="flex flex-col items-center justify-center h-44 sm:h-52 rounded-xl bg-zinc-900 border border-zinc-800 text-zinc-500">
              <Monitor size={32} className="mb-2 opacity-50" />
              <p className="text-xs text-zinc-600 text-center px-4">
                Video thumbnail will appear here
              </p>
            </div>
          </div>
        </div>

        {/* ── YouTube Cookies Section ── */}
        <div className="bg-zinc-900 rounded-xl border border-zinc-800 p-4 mb-5">
          <h3 className="text-xs font-bold text-zinc-300 mb-2">YouTube Cookies</h3>
          <div className="flex items-center gap-1.5 text-xs text-emerald-500 mb-3">
            <CheckCircle size={14} />
            <span className="font-medium">cookies.txt loaded</span>
          </div>
          <button
            type="button"
            className="w-full py-2 px-3 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white text-xs font-medium transition-colors flex items-center justify-center gap-2"
          >
            <Upload size={14} />
            Upload
          </button>
        </div>

        {/* ── Primary Action ── */}
        <button
          type="button"
          onClick={() => navigate('/select-highlights')}
          className="w-full py-3.5 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-bold flex items-center justify-center gap-2 transition-colors mb-4 shadow-lg shadow-indigo-600/20"
        >
          <Play size={18} />
          Find Highlights
        </button>

        {/* ── Text Links ── */}
        <div className="flex items-center justify-center gap-6 text-xs mb-6">
          <button type="button" onClick={() => navigate('/manual-clip')} className="inline-flex items-center gap-1.5 text-emerald-500 hover:text-emerald-400 font-medium transition-colors">
            <Scissors size={14} />
            Manual Clip (set your own time range)
          </button>
          <button type="button" onClick={() => navigate('/session-browser')} className="inline-flex items-center gap-1.5 text-blue-500 hover:text-blue-400 font-medium transition-colors">
            <FolderSearch size={14} />
            Browse Sessions
          </button>
        </div>
      </main>

      {/* ── Footer ── */}
      <footer className="mt-auto border-t border-zinc-800 px-4 sm:px-6 lg:px-8 py-4">
        <div className="max-w-5xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3">
          <p className="text-xs text-zinc-500">© 2026 YT Short Clipper • v0.1.2</p>
          <div className="flex items-center gap-4 text-xs">
            <a
              href="#github"
              className="inline-flex items-center gap-1 text-zinc-400 hover:text-white transition-colors"
            >
              <Star size={13} />
              GitHub
            </a>
            <a
              href="#api-key"
              className="inline-flex items-center gap-1 text-amber-400 hover:text-amber-300 transition-colors"
            >
              <KeyRound size={13} />
              Get AI API Key
            </a>
            <a
              href="#autoklip"
              className="inline-flex items-center gap-1 text-blue-400 hover:text-blue-300 transition-colors"
            >
              <Smartphone size={13} />
              Use AutoKlip (for Web, Android and iOS)
            </a>
          </div>
        </div>
      </footer>
    </div>
  )
}
