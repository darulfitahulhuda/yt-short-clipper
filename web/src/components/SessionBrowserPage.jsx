import { useState, useEffect, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Search, RefreshCw, Play, Trash2, ExternalLink, AlertCircle, LoaderCircle,
} from 'lucide-react'
import ConfirmModal from './ui/ConfirmModal'
import api from '../services/api'

const YT_RE = /(?:youtube\.com\/watch\?v=|youtu\.be\/)([a-zA-Z0-9_-]{11})/

function getThumbnail(session) {
  if (session.thumbnail) return session.thumbnail
  const m = (session.url || '').match(YT_RE)
  return m ? `https://img.youtube.com/vi/${m[1]}/mqdefault.jpg` : ''
}

const STATUS_MAP = {
  highlights_found: { label: 'Highlights Ready', color: 'text-amber-400', dot: 'bg-amber-400' },
  completed:        { label: 'Completed',       color: 'text-emerald-400', dot: 'bg-emerald-400' },
  processing:       { label: 'Processing',      color: 'text-blue-400',   dot: 'bg-blue-400' },
  unknown:          { label: 'Unknown',         color: 'text-zinc-500',   dot: 'bg-zinc-500' },
}

function relativeTime(dateStr) {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  if (isNaN(d.getTime())) return ''
  const diff = Math.floor((Date.now() - d.getTime()) / 1000)
  if (diff < 60) return 'just now'
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`
  if (diff < 2592000) return `${Math.floor(diff / 86400)}d ago`
  return d.toLocaleDateString()
}

export default function SessionBrowserPage() {
  const navigate = useNavigate()
  const [sessions, setSessions] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const [loadingSessionId, setLoadingSessionId] = useState(null)
  const [downloadingId, setDownloadingId] = useState(null)
  const [sourceReady, setSourceReady] = useState({})

  async function fetchSessions() {
    setLoading(true)
    try {
      const { data } = await api.getSessions()
      setSessions(data.sessions || [])
    } catch { setSessions([]) }
    finally { setLoading(false) }
  }

  useEffect(() => { fetchSessions() }, [])

  const filtered = useMemo(() => {
    if (!search.trim()) return sessions
    const q = search.toLowerCase()
    return sessions.filter(s =>
      s.title?.toLowerCase().includes(q) ||
      s.status?.toLowerCase().includes(q)
    )
  }, [sessions, search])

  async function openSession(session) {
    if (loadingSessionId) return
    setLoadingSessionId(session.id)
    try {
      const { data } = await api.getSession(session.id)
      // Pass raw data — HighlightSelectionPage handles mapping
      const highlights = data.highlights || []
      const safeId = encodeURIComponent(session.id)
      navigate(`/dashboard/studio/${safeId}/selection`, {
        state: { url: session.url || '', session_dir: session.session_dir, highlights },
      })
    } catch {
      const safeId = encodeURIComponent(session.id)
      navigate(`/dashboard/studio/${safeId}/selection`, {
        state: { url: session.url || '', session_dir: session.session_dir, highlights: [] },
      })
    } finally {
      setLoadingSessionId(null)
    }
  }

  async function handleDownload(sessionId) {
    setDownloadingId(sessionId)
    try {
      const { data } = await api.downloadSource(sessionId)
      if (data.status === 'done') {
        setSourceReady(prev => ({ ...prev, [sessionId]: data.path }))
      } else {
        // Poll until done
        const poll = setInterval(async () => {
          try {
            const { data: check } = await api.downloadSource(sessionId)
            if (check.status === 'done') {
              setSourceReady(prev => ({ ...prev, [sessionId]: check.path }))
              clearInterval(poll)
              setDownloadingId(null)
            }
          } catch { clearInterval(poll); setDownloadingId(null) }
        }, 3000)
      }
    } catch { /* ignore */ }
    finally { if (downloadingId === sessionId) setDownloadingId(null) }
  }

  async function handleDeleteConfirm() {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await fetch(`http://localhost:8000/api/sessions/delete`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_dir: deleteTarget.session_dir }),
      })
      setSessions(prev => prev.filter(s => s.id !== deleteTarget.id))
    } catch { /* ignore */ }
    finally { setDeleting(false); setDeleteTarget(null) }
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      {/* ── Header ── */}
      <div className="px-6 pt-6 pb-4 max-w-7xl mx-auto w-full">
        <div className="flex items-center justify-between mb-5">
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">Library</h1>
            <p className="text-xs text-zinc-500 mt-0.5">{sessions.length} session{sessions.length !== 1 ? 's' : ''}</p>
          </div>
          <button onClick={fetchSessions} disabled={loading}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-zinc-800/80 hover:bg-zinc-700 text-zinc-400 hover:text-white text-xs font-medium transition-all disabled:opacity-50">
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>
        </div>

        {/* Search */}
        <div className="relative">
          <Search size={15} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-zinc-600" />
          <input type="text" value={search} onChange={e => setSearch(e.target.value)}
            placeholder="Search sessions..."
            className="w-full h-10 pl-10 pr-4 rounded-xl bg-zinc-900/80 border border-zinc-800 text-sm text-zinc-200 placeholder-zinc-600 focus:outline-none focus:border-zinc-600 hover:border-zinc-700 transition-colors" />
        </div>
      </div>

      <main className="flex-1 px-6 pb-8 max-w-7xl mx-auto w-full">
        {loading ? (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
            {Array.from({ length: 8 }).map((_, i) => (
              <div key={i} className="bg-zinc-900 rounded-2xl border border-zinc-800 overflow-hidden animate-pulse">
                <div className="aspect-video bg-zinc-800" />
                <div className="p-4 space-y-2">
                  <div className="h-3 bg-zinc-800 rounded w-3/4" />
                  <div className="h-2.5 bg-zinc-800 rounded w-1/2" />
                </div>
              </div>
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-64 text-zinc-500">
            <AlertCircle size={36} className="opacity-30 mb-3" />
            <p className="text-sm">{search ? 'No matching sessions' : 'No sessions found'}</p>
            <p className="text-xs text-zinc-600 mt-1">
              {search ? 'Try a different search term' : 'Process a video to see sessions here'}
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
            {filtered.map(session => {
              const st = STATUS_MAP[session.status] || STATUS_MAP.unknown
              return (
                <div key={session.id}
                  className="group relative bg-zinc-900 rounded-2xl border border-zinc-800 overflow-hidden transition-all duration-300 hover:border-zinc-700 hover:shadow-lg hover:shadow-black/30">

                  {/* Thumbnail */}
                  <div className="relative aspect-video bg-zinc-800 overflow-hidden">
                    {getThumbnail(session) ? (
                      <img src={getThumbnail(session)} alt=""
                        className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
                        onError={e => { e.target.style.display = 'none'; e.target.parentElement?.classList.add('no-thumb') }} />
                    ) : (
                      <div className="w-full h-full flex items-center justify-center text-zinc-700">
                        <AlertCircle size={24} />
                      </div>
                    )}
                    <div className="absolute inset-0 bg-gradient-to-t from-zinc-900/80 via-transparent to-transparent pointer-events-none" />

                    {/* Status badge (top-left) */}
                    <div className="absolute top-2.5 left-2.5 flex items-center gap-1.5 px-2 py-1 rounded-full bg-black/60 backdrop-blur-sm text-[10px] font-medium">
                      <span className={`w-1.5 h-1.5 rounded-full ${st.dot}`} />
                      <span className={st.color}>{st.label}</span>
                    </div>
                  </div>

                  {/* Hover overlay — full card click */}
                  <div className="absolute inset-0 bg-black/0 group-hover:bg-black/40 transition-all duration-300 z-10 cursor-pointer"
                    onClick={() => {
                      if (session.highlights_count > 0) openSession(session)
                      else if (session.has_clips) navigate(`/dashboard/studio/${session.id}/results`)
                    }}>
                    <div className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-300 flex flex-col items-center justify-center gap-3 pointer-events-none">
                      <div className="flex items-center gap-3 pointer-events-auto">
                        {session.highlights_count > 0 && (
                          <div onClick={e => { e.stopPropagation(); openSession(session) }}
                            className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white/10 backdrop-blur-sm border border-white/20 text-white hover:bg-white/20 transition-all text-[11px] font-semibold cursor-pointer">
                            {loadingSessionId === session.id
                              ? <LoaderCircle size={12} className="animate-spin" />
                              : <Play size={12} />}
                            {loadingSessionId === session.id ? 'Loading...' : 'View Session'}
                          </div>
                        )}
                        {session.has_clips && (
                          <div onClick={e => { e.stopPropagation(); navigate(`/dashboard/studio/${session.id}/results`); }}
                            className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white/10 backdrop-blur-sm border border-white/20 text-white hover:bg-white/20 transition-all text-[11px] font-semibold cursor-pointer">
                            <ExternalLink size={12} /> View Clips
                          </div>
                        )}
                      </div>
                      <div onClick={e => { e.stopPropagation(); setDeleteTarget(session) }}
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-500/20 backdrop-blur-sm border border-red-500/30 text-red-300 hover:bg-red-500/30 transition-all text-[11px] font-semibold cursor-pointer pointer-events-auto">
                        <Trash2 size={12} /> Delete
                      </div>
                    </div>
                  </div>

                  {/* Info */}
                  <div className="p-4">
                    <h3 className="text-sm font-semibold text-white leading-snug line-clamp-2 mb-2">
                      {session.title}
                    </h3>
                    <div className="flex items-center gap-3 text-[11px] text-zinc-500 mb-2.5">
                      <span>🎯 {session.highlights_count}</span>
                      {session.clips_processed > 0 && <span>🎬 {session.clips_processed}</span>}
                      <span className="ml-auto">{relativeTime(session.created_at)}</span>
                    </div>
                    {sourceReady[session.id] ? (
                      <button onClick={e => { e.stopPropagation(); navigate(`/dashboard/studio/${session.id}/edit`) }}
                        className="w-full flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white text-[11px] font-semibold transition-all">
                        Open Editor
                      </button>
                    ) : (
                      <button onClick={e => { e.stopPropagation(); handleDownload(session.id) }}
                        disabled={downloadingId === session.id}
                        className={`w-full flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-[11px] font-semibold transition-all border ${
                          downloadingId === session.id
                            ? 'bg-zinc-800 border-zinc-700 text-zinc-500 cursor-not-allowed'
                            : 'border-zinc-700 text-zinc-300 hover:bg-zinc-800 hover:text-white'
                        }`}>
                        {downloadingId === session.id ? (
                          <><LoaderCircle size={12} className="animate-spin" /> Downloading...</>
                        ) : (
                          <>⬇ Download Source</>
                        )}
                      </button>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </main>

      <ConfirmModal
        isOpen={!!deleteTarget}
        title="Delete Session"
        message={`Are you sure you want to delete "${deleteTarget?.title || 'this session'}"? This will permanently remove all files.`}
        confirmText={deleting ? 'Deleting...' : 'Yes, Delete'}
        onConfirm={handleDeleteConfirm}
        onCancel={() => setDeleteTarget(null)}
        variant="danger"
      />
    </div>
  )
}
