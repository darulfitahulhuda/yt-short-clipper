import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowLeft,
  Clapperboard,
  Play,
  RefreshCw,
  FolderOpen,
  Video as VideoIcon,
  Video as YoutubeIcon,
  ExternalLink,
} from 'lucide-react'

const MOCK_CLIPS = [
  {
    id: 1,
    title: 'Sindiran Tajam Olahraga di Indonesia — Full Pembahasan',
    thumbnail_url: null,
    duration: 38,
    hook_text: 'Kita semua tahu, olahraga di Indonesia tuh selalu jadi bahan perbincangan hangat...',
    folder_name: 'clip_20260705_001',
    uploaded_to_youtube: true,
    youtube_url: 'https://youtube.com/watch?v=mock1',
  },
  {
    id: 2,
    title: 'Reaksi Publik Soal Keputusan Kontroversial',
    thumbnail_url: null,
    duration: 29,
    hook_text: 'Publik langsung bereaksi keras begitu keputusan itu diumumkan...',
    folder_name: 'clip_20260705_002',
    uploaded_to_youtube: false,
    youtube_url: null,
  },
  {
    id: 3,
    title: 'Momen Tak Terduga yang Bikin Ngakak',
    thumbnail_url: null,
    duration: 22,
    hook_text: 'Nggak ada yang nyangka kalau ini bakal terjadi...',
    folder_name: 'clip_20260705_003',
    uploaded_to_youtube: false,
    youtube_url: null,
  },
]

export default function SessionBrowserPage() {
  const navigate = useNavigate()
  const [clips, setClips] = useState(MOCK_CLIPS)
  const [loading, setLoading] = useState(false)

  function playVideo(title) {
    console.log(`[Play] Opening video: ${title}`)
  }

  function openFolder() {
    console.log('[Folder] Opening output folder...')
  }

  function refreshList() {
    setLoading(true)
    setTimeout(() => setLoading(false), 800)
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      {/* ── Header ── */}
      <header className="flex items-center justify-between px-4 sm:px-6 lg:px-8 py-4 border-b border-zinc-800">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
          >
            <ArrowLeft size={20} />
          </button>
          <h1 className="text-lg font-bold text-white sm:text-xl">Browse Videos</h1>
        </div>
        <div className="flex items-center gap-2.5">
          <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-indigo-600/20 text-indigo-400">
            <Clapperboard size={18} />
          </div>
          <div className="hidden sm:block">
            <p className="text-xs font-bold text-white leading-tight">YT Short Clipper</p>
            <p className="text-[9px] text-zinc-500 leading-tight">
              Turn long YouTube videos into viral shorts — Powered by AI
            </p>
          </div>
        </div>
      </header>

      {/* ── Video List ── */}
      <main className="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 py-4">
        <div className="max-w-4xl mx-auto">
          {clips.length === 0 && !loading && (
            <div className="flex flex-col items-center justify-center h-64 text-zinc-500">
              <p className="text-sm">📹 No videos found</p>
              <p className="text-xs text-zinc-600 mt-1">Process a video to see it here</p>
            </div>
          )}

          {loading && (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="bg-zinc-900 rounded-xl border border-zinc-800 p-4 animate-pulse">
                  <div className="flex gap-4">
                    <div className="w-[140px] h-[80px] rounded-lg bg-zinc-800 shrink-0" />
                    <div className="flex-1 space-y-2">
                      <div className="h-4 bg-zinc-800 rounded w-3/4" />
                      <div className="h-3 bg-zinc-800 rounded w-1/2" />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {!loading && clips.length > 0 && (
            <div className="space-y-3">
              {clips.map((clip) => (
                <div
                  key={clip.id}
                  className="bg-zinc-900 rounded-xl border border-zinc-800 p-4 shadow-sm"
                >
                  <div className="flex flex-col sm:flex-row gap-4">
                    {/* Thumbnail */}
                    <div className="w-full sm:w-[140px] h-[80px] shrink-0 rounded-lg bg-zinc-800 flex items-center justify-center border border-zinc-700">
                      {clip.thumbnail_url ? (
                        <img
                          src={clip.thumbnail_url}
                          alt={clip.title}
                          className="w-full h-full object-cover rounded-lg"
                        />
                      ) : (
                        <VideoIcon size={24} className="text-zinc-600" />
                      )}
                    </div>

                    {/* Info */}
                    <div className="flex-1 min-w-0">
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="text-sm font-bold text-white truncate">
                          {clip.title.length > 50 ? clip.title.slice(0, 50) + '...' : clip.title}
                        </h3>
                        {clip.uploaded_to_youtube && (
                          <button
                            type="button"
                            onClick={() => console.log('[YouTube] Open:', clip.youtube_url)}
                            className="shrink-0 text-red-500 hover:text-red-400 transition-colors"
                          >
                            <YoutubeIcon size={16} />
                          </button>
                        )}
                      </div>

                      <p className="text-xs text-zinc-400 truncate mt-1">
                        ⏱️ {clip.duration}s • {clip.hook_text.slice(0, 50)}...
                      </p>
                      <p className="text-[11px] text-zinc-500 mt-0.5">📅 {clip.folder_name}</p>

                      {/* Action Buttons */}
                      <div className="flex flex-wrap items-center gap-2 mt-3">
                        <button
                          type="button"
                          onClick={() => playVideo(clip.title)}
                          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-[11px] font-bold transition-colors"
                        >
                          <Play size={12} />
                          Play Video
                        </button>

                        {clip.uploaded_to_youtube ? (
                          <span className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-700/50 text-emerald-300 text-[11px] font-bold">
                            ✓ Uploaded to YouTube
                          </span>
                        ) : (
                          <button
                            type="button"
                            onClick={() => console.log('[Upload] YouTube:', clip.title)}
                            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-[11px] font-bold transition-colors"
                          >
                            <ExternalLink size={12} />
                            Upload to YouTube
                          </button>
                        )}

                        <button
                          type="button"
                          onClick={() => console.log('[Upload] Repliz:', clip.title)}
                          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-[11px] font-bold transition-colors"
                        >
                          <ExternalLink size={12} />
                          Upload via Repliz
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </main>

      {/* ── Bottom Navigation ── */}
      <footer className="border-t border-zinc-800 px-4 sm:px-6 lg:px-8 py-3">
        <div className="max-w-4xl mx-auto flex gap-3">
          <button
            type="button"
            onClick={refreshList}
            disabled={loading}
            className="flex-1 flex items-center justify-center gap-2 h-12 rounded-xl bg-zinc-800 hover:bg-zinc-700 disabled:bg-zinc-800/50 disabled:text-zinc-600 text-zinc-300 text-sm font-bold transition-colors"
          >
            <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>
          <button
            type="button"
            onClick={openFolder}
            className="flex-1 flex items-center justify-center gap-2 h-12 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm font-bold transition-colors"
          >
            <FolderOpen size={16} />
            Open Output Folder
          </button>
        </div>
      </footer>
    </div>
  )
}
