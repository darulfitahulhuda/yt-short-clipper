import { useState, useEffect, useRef, useCallback } from 'react'
import { useNavigate, useLocation, useParams } from 'react-router-dom'
import {
  ArrowLeft, MessageSquareText, Anchor, Mic, X,
  CheckCircle2, Circle, LoaderCircle, Clock, Play,
  FileText, Sparkles, ChevronDown, ChevronUp, Download,
} from 'lucide-react'
import api from '../services/api'
import ConfirmModal from './ui/ConfirmModal'

function parseSeconds(ts) {
  if (!ts) return 0
  const s = ts.replace(',', '.').trim()
  const parts = s.split(':').map(Number)
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2]
  if (parts.length === 2) return parts[0] * 60 + parts[1]
  return parts[0] || 0
}

function mapHighlight(h, i) {
  const startTime = h.start_time || h.startTime || '00:00:00'
  const endTime = h.end_time || h.endTime || '00:00:10'
  const computed = parseSeconds(endTime) - parseSeconds(startTime)
  return {
    id: h.id || (i + 1), rank: i + 1, title: h.title || h.hook_text || `Highlight #${i + 1}`,
    description: h.description || '',
    viralityScore: h.virality_score || h.viralityScore || 5,
    viralTier: h.viral_tier || '', viralScore100: h.viral_score_100 || 0,
    hookText: h.hook_text || '',
    transcriptText: h.transcript_text || h.reasoning || '',
    startTime, endTime,
    durationSeconds: Math.round((h.duration_seconds || h.durationSeconds || Math.max(computed, 0) || 10) * 10) / 10,
    checked: true,
    isDownloaded: Boolean(h.is_downloaded),
    downloadPath: h.is_downloaded || '',
  }
}

function ViralityBadge({ score }) {
  const isHigh = score >= 7
  const isMed = score >= 5
  const color = isHigh ? 'from-emerald-600 to-emerald-500' : isMed ? 'from-amber-600 to-amber-500' : 'from-red-600 to-red-500'
  const label = isHigh ? '🔥 High' : isMed ? '⚡ Medium' : '📉 Low'

  return (
    <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-gradient-to-r ${color} text-white text-[10px] font-bold leading-none shadow-sm`}>
      {label} · {score}/10
    </span>
  )
}

function TimelineBar({ start, end, totalDuration }) {
  const pct = totalDuration > 0 ? ((end - start) / totalDuration) * 100 : 0
  const left = totalDuration > 0 ? (start / totalDuration) * 100 : 0
  return (
    <div className="relative w-full h-1 bg-zinc-800 rounded-full overflow-hidden">
      <div
        className="absolute h-full bg-gradient-to-r from-indigo-500 to-purple-500 rounded-full"
        style={{ left: `${left}%`, width: `${Math.max(pct, 2)}%` }}
      />
    </div>
  )
}

function HighlightCard({ highlight, onToggle, onAttach, onClear, attachedFile, onDownload, downloadingId, downloadProgress, onOpenEditor }) {
  const [expanded, setExpanded] = useState(false)
  const prog = downloadProgress
  const isDl = downloadingId?.has?.(highlight.id)
  const isDone = highlight.isDownloaded

  return (
    <div className="group bg-zinc-900/60 border border-zinc-800 rounded-xl p-5 transition-all hover:shadow-lg hover:shadow-indigo-500/5 hover:border-zinc-700">
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-3 min-w-0 flex-1">
          <button type="button" onClick={() => onToggle(highlight.id)} className="shrink-0 mt-0.5">
            {highlight.checked ? (
              <div className="w-5 h-5 rounded-full bg-indigo-500 flex items-center justify-center shadow-sm shadow-indigo-500/30">
                <CheckCircle2 size={14} className="text-white" />
              </div>
            ) : (
              <Circle size={20} className="text-zinc-600 group-hover:text-zinc-400 transition-colors" />
            )}
          </button>
          <div className="min-w-0">
            <h3 className="text-sm font-semibold text-white truncate leading-snug">
              <span className="text-indigo-400 font-bold mr-1">#{highlight.rank}</span>
              {highlight.title}
            </h3>
            {highlight.description && (
              <p className="text-xs text-zinc-400 leading-relaxed line-clamp-2 mt-1">{highlight.description}</p>
            )}
          </div>
        </div>
        <ViralityBadge score={highlight.viralityScore} />
      </div>

      {highlight.hookText && (
        <div className="flex items-start gap-2 mb-3 pl-8">
          <Sparkles size={14} className="text-amber-400 shrink-0 mt-0.5" />
          <p className="text-sm text-amber-400/90 leading-snug">{highlight.hookText}</p>
        </div>
      )}

      {/* Transcript accordion */}
      <div className="mb-3 pl-8">
        <button
          type="button"
          onClick={() => setExpanded(!expanded)}
          className="w-full flex items-center gap-2 px-3.5 py-2 rounded-lg bg-zinc-900/80 border border-zinc-800/50 hover:border-zinc-700 transition-all text-left"
        >
          <FileText size={13} className="text-zinc-500 shrink-0" />
          <span className="text-[11px] font-medium text-zinc-400 flex-1">Transcript</span>
          {expanded ? (
            <ChevronUp size={14} className="text-zinc-500 shrink-0" />
          ) : (
            <ChevronDown size={14} className="text-zinc-500 shrink-0" />
          )}
        </button>
        {expanded && (
          <div className="mt-1.5 max-h-32 overflow-y-auto bg-zinc-900/50 rounded-lg px-3.5 py-3 border border-zinc-800/40 scrollbar-thin scrollbar-thumb-zinc-800 scrollbar-track-transparent">
            <p className="text-[12px] text-zinc-400 leading-relaxed font-mono whitespace-pre-wrap">
              {highlight.transcriptText || 'No transcript available.'}
            </p>
          </div>
        )}
      </div>

      <div className="flex items-center gap-3 mb-3 pl-8">
        <Clock size={13} className="text-zinc-500 shrink-0" />
        <span className="text-xs text-zinc-500 font-mono">
          {highlight.startTime} → {highlight.endTime}
        </span>
        <span className="text-[11px] text-zinc-600 font-medium bg-zinc-800/80 px-2 py-0.5 rounded-md">
          {highlight.durationSeconds}s
        </span>
      </div>

      <div className="pl-8 mb-4">
        <TimelineBar start={0} end={highlight.durationSeconds} totalDuration={60} />
      </div>

      <div className="flex items-center gap-2 pl-8">
        <button
          type="button"
          onClick={() => onAttach(highlight.id)}
          className={`flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-lg text-[11px] font-semibold transition-all border ${attachedFile
            ? 'bg-emerald-600/10 border-emerald-600/30 text-emerald-400 hover:bg-emerald-600/20'
            : 'border-zinc-700 text-zinc-400 hover:text-zinc-200 hover:border-zinc-600 hover:bg-zinc-800/50'
            }`}
        >
          <Mic size={13} />
          {attachedFile || 'Attach MP3'}
        </button>
        {attachedFile && (
          <button
            type="button"
            onClick={() => onClear(highlight.id)}
            className="p-2 rounded-lg text-zinc-600 hover:text-red-400 hover:bg-zinc-800 transition-colors"
          >
            <X size={14} />
          </button>
        )}
        {isDone ? (
          <button
            type="button"
            onClick={() => onOpenEditor && onOpenEditor(highlight.id)}
            className="flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg text-[11px] font-bold transition-all ml-auto
              bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white shadow-lg shadow-indigo-600/20"
          >
            <FileText size={13} />
            Open Editor
          </button>
        ) : (
          <button
            type="button"
            onClick={() => onDownload(highlight.id, highlight.startTime, highlight.endTime, highlight.title)}
            disabled={isDl}
            className={`flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-lg text-[11px] font-semibold transition-all border ml-auto ${'border-zinc-700 text-zinc-400 hover:text-zinc-200 hover:border-zinc-600 hover:bg-zinc-800/50'
              } disabled:opacity-50 disabled:cursor-not-allowed`}
          >
            {isDl ? <LoaderCircle size={13} className="animate-spin" /> : <Download size={13} />}
            {isDl && prog ? `${prog.percent}%` : isDl ? '...' : 'Download'}
          </button>
        )}
      </div>
      {isDl && prog && (
        <div className="mt-3 pl-8">
          <div className="w-full h-1 bg-zinc-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-indigo-500 to-violet-500 rounded-full transition-all duration-300"
              style={{ width: `${prog.percent}%` }}
            />
          </div>
          <p className="text-[10px] text-zinc-500 mt-1 font-mono">{prog.message}</p>
        </div>
      )}
    </div>
  )
}

export default function HighlightSelectionPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const { taskId: paramTaskId } = useParams()
  const routeState = location.state

  const [highlights, setHighlights] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [captionEnabled, setCaptionEnabled] = useState(true)
  const [hookEnabled, setHookEnabled] = useState(true)
  const [attachedFiles, setAttachedFiles] = useState({})
  const [isProcessing, setIsProcessing] = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)
  const [downloadingClipIds, setDownloadingClipIds] = useState(new Set())
  const [downloadProgress, setDownloadProgress] = useState({})
  const [sessionDir, setSessionDir] = useState(routeState?.session_dir || '')
  const [sourceUrl, setSourceUrl] = useState(routeState?.url || '')

  useEffect(() => {
    const fetchHighlights = async () => {
      const url = routeState?.url
      // paramTaskId survives refresh (from URL). routeState is lost on refresh.
      const sessionId = paramTaskId || (routeState?.session_dir ? true : null)

      // Try route state first
      if (routeState?.highlights?.length) {
        setHighlights(routeState.highlights.map(mapHighlight))
        setLoading(false); return
      }

      // Fallback: load from session API (handles page refresh)
      if (sessionId) {
        try {
          const { data } = await api.getSession(sessionId)
          setHighlights((data.highlights || []).map(mapHighlight))
          if (data.session_dir) setSessionDir(data.session_dir)
          if (data.url) setSourceUrl(data.url)
          setLoading(false); return
        } catch { /* fall through to API */ }
      }

      if (!url) { setError('No YouTube URL provided.'); setLoading(false); return }
      try {
        setLoading(true)
        const { data } = await api.findHighlights({ url, num_clips: routeState?.num_clips || 10, subtitle_language: routeState?.subtitle_language || 'id' })
        const items = (data.highlights || []).map(mapHighlight)
        setHighlights(items.length ? items : (routeState?.highlights || []))
      } catch (err) { setError(err.response?.data?.detail || err.message || 'Failed to load highlights') }
      finally { setLoading(false) }
    }
    fetchHighlights()
  }, [])

  const toggleHighlight = (id) => setHighlights((prev) => prev.map((h) => h.id === id ? { ...h, checked: !h.checked } : h))
  const selectAll = () => setHighlights((prev) => prev.map((h) => ({ ...h, checked: true })))
  const deselectAll = () => setHighlights((prev) => prev.map((h) => ({ ...h, checked: false })))
  const fileInputRef = useRef(null)
  const attachTargetRef = useRef(null)
  const handleAttach = (id) => {
    attachTargetRef.current = id
    fileInputRef.current?.click()
  }
  const handleFileSelected = async (e) => {
    const file = e.target.files?.[0]
    if (!file || !attachTargetRef.current) return
    try {
      const formData = new FormData()
      formData.append('file', file)
      const resp = await fetch('http://localhost:8000/api/audio/upload', { method: 'POST', body: formData })
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const data = await resp.json()
      setAttachedFiles((prev) => ({ ...prev, [attachTargetRef.current]: data.path }))
    } catch { /* silent */ }
    e.target.value = ''
  }
  const handleClear = (id) => setAttachedFiles((prev) => { const n = { ...prev }; delete n[id]; return n })
  const handleOpenEditor = (clipId) => {
    const sessionId = paramTaskId || routeState?.session_dir?.split('/').pop() || ''
    navigate(`/dashboard/studio/${sessionId}/edit/${clipId}`)
  }
  const handleDownloadClip = async (id, url, start, end, sessionDir, title) => {
    // Prevent double download
    const h = highlights.find(x => x.id === id)
    if (!h || h.isDownloaded) return
    setDownloadingClipIds(prev => new Set(prev).add(id))
    setDownloadProgress(prev => ({ ...prev, [id]: { percent: 0, message: 'Starting...' } }))
    try {
      const resp = await fetch('http://localhost:8000/api/clip/download-async', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url, start_time: start, end_time: end, session_dir: sessionDir || '', title: title || '', clip_id: id }),
      })
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const { task_id } = await resp.json()

      // Poll progress
      let ok = true
      let done = false
      let mediaUrl = ''
      while (!done) {
        const { data } = await api.getStatus(task_id)
        const pct = Math.round((data.progress || 0) * 100)
        setDownloadProgress(prev => ({ ...prev, [id]: { percent: pct, message: data.message || '' } }))
        if (data.status === 'done') {
          const sid = paramTaskId || sessionDir?.split('/').pop() || ''
          mediaUrl = data.media_url || (sid ? `/media/sessions/${sid}/download/${id}.mp4` : '')
          if (mediaUrl) {
            window.open(`http://localhost:8000${mediaUrl}`, '_blank')
          }
          ok = true; done = true
        } else if (data.status === 'error') {
          console.error('Download failed:', data.error)
          ok = false; done = true
        } else if (data.status === 'cancelled') {
          ok = false; done = true
        }
        if (!done) await new Promise(r => setTimeout(r, 400))
      }
      if (ok) {
        // Persist to backend — wait for response before updating UI
        const sid = paramTaskId || sessionDir?.split('/').pop() || ''
        if (sid && mediaUrl) {
          try {
            const patchResp = await fetch(`http://localhost:8000/api/sessions/${sid}/clips/${id}/status`, {
              method: 'PATCH',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ is_downloaded: mediaUrl }),
            })
            if (!patchResp.ok) throw new Error(`HTTP ${patchResp.status}`)
          } catch (e) {
            console.warn('Failed to persist download status, fallback to local only:', e)
          }
        }
        // Update local state
        setHighlights(prev => prev.map(h => h.id === id ? { ...h, isDownloaded: mediaUrl || true } : h))
      }
    } catch (e) { console.error(e) }
    finally { setDownloadingClipIds(prev => { const n = new Set(prev); n.delete(id); return n }); setDownloadProgress(prev => { const n = { ...prev }; delete n[id]; return n }) }
  }
  const handleProcessConfirmed = async () => {
    setShowConfirm(false)
    const selected = highlights.filter((h) => h.checked)
    if (!selected.length) { setError('Select at least one highlight'); return }
    setError(''); setIsProcessing(true)
    try {
      const { data } = await api.processSelectedHighlights({
        url: routeState?.url || '',
        session_dir: routeState?.session_dir || '',
        session_id: paramTaskId && paramTaskId !== 'new' ? paramTaskId : '',
        selected_highlights: selected.map((h) => ({
          id: h.id,
          start_time: h.startTime, end_time: h.endTime, title: h.title, hook_text: h.hookText,
          description: h.description || '', virality_score: h.viralityScore, transcript_text: h.transcriptText,
          custom_audio_path: attachedFiles[h.id] || '',
          pan_segments: h.panSegments || [],
          speaker_segments: h.speakerSegments || [],
        })), add_captions: captionEnabled, add_hook: hookEnabled,
      })
      // Navigate to processing page so user sees live progress bars
      navigate(`/dashboard/studio/${data.task_id}/processing`)
    } catch (err) { setError(err.response?.data?.detail || err.message || 'Failed to process') }
    finally { setIsProcessing(false) }
  }

  const selectedCount = highlights.filter((h) => h.checked).length

  if (loading) return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',sans-serif] flex items-center justify-center">
      <div className="text-center"><LoaderCircle size={32} className="animate-spin text-indigo-500 mx-auto mb-3" /><p className="text-sm text-zinc-400">Finding highlights with AI...</p></div>
    </div>
  )

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',sans-serif]">
      {/* ── Sticky Glass Header ── */}
      <header className="sticky top-0 z-30 bg-zinc-950/80 backdrop-blur-md border-b border-zinc-800/60">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <button type="button" onClick={() => navigate(-1)} className="p-2 rounded-lg text-zinc-500 hover:text-white hover:bg-zinc-800 transition-colors">
              <ArrowLeft size={18} />
            </button>
            <div>
              <h1 className="text-lg font-bold text-white tracking-tight">Select Highlights</h1>
              <p className="text-xs text-zinc-500 mt-0.5">Choose clips to process into short videos</p>
            </div>
          </div>

          {/* ── Floating Enhancements ── */}
          <div className="hidden md:flex items-center gap-4 bg-zinc-900/60 border border-zinc-800 rounded-xl px-4 py-2.5 backdrop-blur-sm">
            <span className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider">Enhance</span>
            <button type="button" onClick={() => setCaptionEnabled(!captionEnabled)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all border ${captionEnabled ? 'bg-indigo-600/20 border-indigo-600/40 text-indigo-400' : 'border-zinc-800 text-zinc-500 hover:text-zinc-300'
                }`}>
              <MessageSquareText size={13} /> Captions
            </button>
            <button type="button" onClick={() => setHookEnabled(!hookEnabled)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all border ${hookEnabled ? 'bg-indigo-600/20 border-indigo-600/40 text-indigo-400' : 'border-zinc-800 text-zinc-500 hover:text-zinc-300'
                }`}>
              <Anchor size={13} /> Hook
            </button>
          </div>
        </div>
      </header>

      {/* ── Main Grid 30/70 — full viewport height ── */}
      <div className="max-w-7xl mx-auto px-6 flex gap-6 h-[calc(100vh-4rem)]">
        {/* Left Column 30% — Sticky Meta */}
        <aside className="hidden md:block w-[30%] shrink-0 py-6">
          <div className="sticky top-6 space-y-4">
            <div className="bg-zinc-900/40 border border-zinc-800 rounded-xl p-5">
              <h2 className="text-sm font-semibold text-white mb-1">Session Overview</h2>
              <p className="text-xs text-zinc-500 mb-4">{highlights.length} highlights detected</p>
              <div className="space-y-3">
                <div className="flex items-center justify-between text-xs"><span className="text-zinc-500">Selected</span><span className="font-medium text-white">{selectedCount}</span></div>
                <div className="flex items-center justify-between text-xs"><span className="text-zinc-500">Duration range</span><span className="font-medium text-white">—</span></div>
                <div className="flex items-center justify-between text-xs"><span className="text-zinc-500">Status</span><span className="text-emerald-500 font-medium">Ready</span></div>
              </div>
            </div>

            <div className="bg-zinc-900/40 border border-zinc-800 rounded-xl p-5">
              <p className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-3">Virality Legend</p>
              <div className="space-y-2">
                {[{ s: '7-10', l: 'High', c: 'from-emerald-600 to-emerald-500' }, { s: '5-6', l: 'Medium', c: 'from-amber-600 to-amber-500' }, { s: '1-4', l: 'Low', c: 'from-red-600 to-red-500' }].map((i) => (
                  <div key={i.l} className="flex items-center gap-2 text-xs">
                    <span className={`inline-block w-3 h-3 rounded-full bg-gradient-to-r ${i.c}`} />
                    <span className="text-zinc-400">{i.l}</span>
                    <span className="text-zinc-600">{i.s}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </aside>

        {/* Right Column 70% — Scrollable cards */}
        <main className="flex-1 min-w-0 overflow-y-auto py-6 pb-28 space-y-4 scrollbar-thin scrollbar-thumb-zinc-800 scrollbar-track-transparent">
          <input ref={fileInputRef} type="file" accept=".mp3,.wav,.m4a,.aac" className="hidden" onChange={handleFileSelected} />
          {error && <p className="text-xs text-red-400 text-center mb-2">{error}</p>}

          {/* Mobile enhancements bar */}
          <div className="md:hidden flex items-center gap-3 bg-zinc-900/60 border border-zinc-800 rounded-xl px-4 py-2.5">
            <span className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider">Enhance</span>
            <button type="button" onClick={() => setCaptionEnabled(!captionEnabled)}
              className={`px-2.5 py-1 rounded-lg text-[10px] font-medium border transition-all ${captionEnabled ? 'bg-indigo-600/20 border-indigo-600/40 text-indigo-400' : 'border-zinc-800 text-zinc-500'}`}>
              Captions
            </button>
            <button type="button" onClick={() => setHookEnabled(!hookEnabled)}
              className={`px-2.5 py-1 rounded-lg text-[10px] font-medium border transition-all ${hookEnabled ? 'bg-indigo-600/20 border-indigo-600/40 text-indigo-400' : 'border-zinc-800 text-zinc-500'}`}>
              Hook
            </button>
          </div>

          {highlights.map((h, i) => (
            <HighlightCard
              key={h.id} highlight={h} index={i}
              onToggle={toggleHighlight} onAttach={handleAttach} onClear={handleClear}
              attachedFile={attachedFiles[h.id] || null}
              onDownload={(id, start, end, title) => handleDownloadClip(id, sourceUrl || routeState?.url || '', start, end, sessionDir, title || '')}
              downloadingId={downloadingClipIds}
              downloadProgress={downloadProgress[h.id]}
              onOpenEditor={handleOpenEditor}
            />
          ))}

          {/* Spacer for floating bar */}
          <div className="h-4" />
        </main>
      </div>

      {/* ── Floating Action Bar ── */}
      <div className="fixed bottom-0 left-0 right-0 z-40 bg-zinc-950/80 backdrop-blur-md border-t border-zinc-800/60">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center gap-3">
          <button type="button" onClick={selectAll}
            className="px-4 py-2 rounded-lg text-xs font-medium border border-zinc-700 text-zinc-300 hover:text-white hover:border-zinc-500 transition-all">
            ✓ Select All
          </button>
          <button type="button" onClick={deselectAll}
            className="px-4 py-2 rounded-lg text-xs font-medium border border-zinc-700 text-zinc-300 hover:text-white hover:border-zinc-500 transition-all">
            ✕ Deselect All
          </button>
          <div className="flex-1" />
          <span className="text-xs text-zinc-500">{selectedCount} of {highlights.length} selected</span>
          <button type="button" onClick={() => setShowConfirm(true)} disabled={isProcessing || !selectedCount}
            className="px-6 py-2.5 rounded-xl text-xs font-bold bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 disabled:from-zinc-700 disabled:to-zinc-700 disabled:cursor-not-allowed text-white transition-all shadow-lg shadow-indigo-600/20 flex items-center gap-2">
            {isProcessing ? <LoaderCircle size={14} className="animate-spin" /> : <Play size={14} />}
            {isProcessing ? 'Processing...' : `Process (${selectedCount})`}
          </button>
        </div>
      </div>

      <ConfirmModal
        isOpen={showConfirm} title="Confirm Processing"
        message="Are you sure you want to process the selected highlights? This will start video rendering for each selected clip."
        confirmText={`Yes, Process (${selectedCount} clips)`}
        onConfirm={handleProcessConfirmed} onCancel={() => setShowConfirm(false)} variant="indigo"
      />

      <style>{`
        ::-webkit-scrollbar { width: 6px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-thumb { background: #27272a; border-radius: 3px; }
        ::-webkit-scrollbar-thumb:hover { background: #3f3f46; }
      `}</style>
    </div>
  )
}
