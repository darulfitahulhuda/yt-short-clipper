import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Play, FolderOpen, Video, ArrowLeft } from 'lucide-react'

const MOCK_CLIPS = [
  {
    id: 1,
    title: 'Sindiran Tajam Olahraga di Indonesia — Full Pembahasan',
    hook_text: 'Kita semua tahu, olahraga di Indonesia tuh selalu jadi bahan perbincangan hangat...',
    duration: 38,
    folder: 'clip_001',
  },
  {
    id: 2,
    title: 'Reaksi Publik Soal Keputusan Kontroversial',
    hook_text: 'Publik langsung bereaksi keras begitu keputusan itu diumumkan...',
    duration: 29,
    folder: 'clip_002',
  },
  {
    id: 3,
    title: 'Momen Tak Terduga yang Bikin Ngakak',
    hook_text: 'Nggak ada yang nyangka kalau ini bakal terjadi...',
    duration: 22,
    folder: 'clip_003',
  },
]

function SmallBtn({ children, className = '', onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex items-center justify-center gap-1 px-2.5 py-1.5 rounded-md text-[10px] font-bold leading-none transition-colors ${className}`}
    >
      {children}
    </button>
  )
}

export default function ResultsPage() {
  const navigate = useNavigate()
  const [clips] = useState(MOCK_CLIPS)

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      {/* ── Header ── */}
      <header className="flex items-center justify-between px-4 sm:px-6 lg:px-8 py-4 border-b border-zinc-800">
        <h1 className="text-xl font-bold text-white sm:text-2xl">📋 Results</h1>
        <div className="flex items-center gap-2">
          <button
            type="button"
            className="px-3 py-1.5 rounded-lg bg-purple-700 hover:bg-purple-600 text-white text-[11px] font-bold transition-colors"
          >
            📝 SEO All
          </button>
          <button
            type="button"
            className="px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-500 text-white text-[11px] font-bold transition-colors"
          >
            📤 Upload All to YT
          </button>
          <button
            type="button"
            className="px-3 py-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 text-white text-[11px] font-bold transition-colors"
          >
            🔢 Token Usage
          </button>
        </div>
      </header>

      {/* ── Clips List ── */}
      <main className="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 py-4 max-w-5xl mx-auto w-full">
        {clips.length === 0 ? (
          <div className="flex items-center justify-center h-64">
            <p className="text-zinc-500 text-sm">No clips found</p>
          </div>
        ) : (
          <div className="space-y-3">
            {clips.map((clip) => (
              <div
                key={clip.id}
                className="flex items-center gap-4 bg-zinc-900 rounded-xl border border-zinc-800 p-3"
              >
                {/* Thumbnail */}
                <div className="w-[120px] h-[80px] shrink-0 rounded-lg bg-zinc-800 flex items-center justify-center border border-zinc-700">
                  <Video size={24} className="text-zinc-600" />
                </div>

                {/* Info */}
                <div className="flex-1 min-w-0">
                  <h3 className="text-sm font-bold text-white truncate">{clip.title.slice(0, 40)}{clip.title.length > 40 ? '...' : ''}</h3>
                  <p className="text-xs text-zinc-400 truncate mt-0.5">Hook: {clip.hook_text}</p>
                  <p className="text-[11px] text-zinc-500 mt-0.5">Duration: {clip.duration}s</p>
                </div>

                {/* Actions */}
                <div className="flex flex-wrap items-center gap-1.5 shrink-0 max-w-[420px]">
                  <button
                    type="button"
                    className="flex items-center justify-center w-8 h-7 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-300 transition-colors"
                  >
                    <Play size={13} />
                  </button>
                  <button
                    type="button"
                    className="flex items-center justify-center w-8 h-7 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-300 transition-colors"
                  >
                    <FolderOpen size={13} />
                  </button>
                  <SmallBtn className="bg-purple-700 hover:bg-purple-600 text-white">📤 Repliz</SmallBtn>
                  <SmallBtn className="bg-red-600 hover:bg-red-500 text-white">⬆️ YT</SmallBtn>
                  <SmallBtn className="bg-blue-600 hover:bg-blue-500 text-white">📘 FB</SmallBtn>
                  <SmallBtn className="bg-purple-700 hover:bg-purple-600 text-white">📝 SEO</SmallBtn>
                  <SmallBtn className="bg-orange-500 hover:bg-orange-400 text-white">🎤 Hook</SmallBtn>
                  <SmallBtn className="bg-purple-700 hover:bg-purple-600 text-white">🎤 MP3</SmallBtn>
                  <SmallBtn className="bg-teal-600 hover:bg-teal-500 text-white">🏷️ Credit</SmallBtn>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>

      {/* ── Bottom Bar ── */}
      <footer className="border-t border-zinc-800 px-4 sm:px-6 lg:px-8 py-3">
        <div className="max-w-5xl mx-auto flex gap-3">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="flex-1 flex items-center justify-center gap-2 h-12 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm font-bold transition-colors"
          >
            <ArrowLeft size={16} />
            Back
          </button>
          <button
            type="button"
            className="flex-1 flex items-center justify-center gap-2 h-12 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm font-bold transition-colors"
          >
            <FolderOpen size={16} />
            Open Folder
          </button>
          <button
            type="button"
            onClick={() => navigate('/')}
            className="flex-1 flex items-center justify-center gap-2 h-12 rounded-xl bg-green-600 hover:bg-green-500 text-white text-sm font-bold transition-colors"
          >
            🏠
            New Clip
          </button>
        </div>
      </footer>
    </div>
  )
}
