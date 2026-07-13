import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Plus, X, MessageSquareText, Anchor, LoaderCircle } from 'lucide-react'
import api from '../services/api'

function ClipRow({ index, start, end, title, onChange, onRemove }) {
  return (
    <div className="bg-zinc-900 rounded-xl border border-zinc-800 p-3.5">
      <div className="flex items-start gap-2 mb-3">
        <span className="text-sm font-bold text-indigo-500 shrink-0 mt-1.5">#{index}</span>
        <div className="flex-1 grid grid-cols-2 gap-2">
          <div>
            <label className="block text-[10px] text-zinc-500 mb-0.5">Start (HH:MM:SS)</label>
            <input
              type="text"
              value={start}
              onChange={(e) => onChange(index - 1, 'start', e.target.value)}
              placeholder="00:00:00"
              className="w-full h-8 px-2.5 rounded-lg bg-zinc-950 border border-zinc-700 text-sm text-zinc-200 text-center placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            />
          </div>
          <div>
            <label className="block text-[10px] text-zinc-500 mb-0.5">End (HH:MM:SS)</label>
            <input
              type="text"
              value={end}
              onChange={(e) => onChange(index - 1, 'end', e.target.value)}
              placeholder="00:00:10"
              className="w-full h-8 px-2.5 rounded-lg bg-zinc-950 border border-zinc-700 text-sm text-zinc-200 text-center placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            />
          </div>
        </div>
        <button
          type="button"
          onClick={onRemove}
          className="mt-1.5 flex items-center justify-center w-8 h-8 rounded-lg bg-red-900/60 hover:bg-red-800 text-red-300 transition-colors shrink-0"
        >
          <X size={14} />
        </button>
      </div>
      <div>
        <label className="block text-[10px] text-zinc-500 mb-0.5">Title (optional)</label>
        <input
          type="text"
          value={title}
          onChange={(e) => onChange(index - 1, 'title', e.target.value)}
          placeholder="Clip title..."
          className="w-full h-8 px-2.5 rounded-lg bg-zinc-950 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
        />
      </div>
    </div>
  )
}

function Toggle({ checked, onChange, label, icon: Icon }) {
  return (
    <div className="flex items-center justify-between py-2.5 px-4 first:pt-3 last:pb-3">
      <div className="flex items-center gap-2.5">
        {Icon && <Icon size={16} className="text-zinc-400" />}
        <span className="text-sm font-medium text-zinc-200">{label}</span>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={onChange}
        className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full border-2 border-transparent transition-colors ${
          checked ? 'bg-indigo-600' : 'bg-zinc-700'
        }`}
      >
        <span className={`pointer-events-none inline-block h-4 w-4 rounded-full bg-white shadow-sm ring-0 transition-transform ${
          checked ? 'translate-x-4' : 'translate-x-0'
        }`} />
      </button>
    </div>
  )
}

export default function ManualClipPage() {
  const navigate = useNavigate()
  const [url, setUrl] = useState('')
  const [clips, setClips] = useState([{ start: '', end: '', title: '' }])
  const [captionEnabled, setCaptionEnabled] = useState(true)
  const [hookEnabled, setHookEnabled] = useState(true)
  const [isProcessing, setIsProcessing] = useState(false)
  const [error, setError] = useState('')

  function updateClip(index, field, value) {
    setClips((prev) => {
      const next = [...prev]
      next[index] = { ...next[index], [field]: value }
      return next
    })
  }

  function addClip() {
    setClips((prev) => [...prev, { start: '', end: '', title: '' }])
    setTimeout(() => {
      const container = document.getElementById('clip-list-end')
      container?.scrollIntoView({ behavior: 'smooth' })
    }, 50)
  }

  function removeClip(index) {
    if (clips.length <= 1) return
    setClips((prev) => prev.filter((_, i) => i !== index))
  }

  async function handleProcess() {
    if (!url.trim()) {
      setError('Please enter a YouTube URL.')
      return
    }
    const validClips = clips.filter((c) => c.start.trim() && c.end.trim())
    if (validClips.length === 0) {
      setError('Please add at least one clip with start and end times.')
      return
    }
    setError('')
    setIsProcessing(true)
    try {
      const payload = {
        url: url.trim(),
        clips: validClips.map((c) => ({
          start_time: c.start.trim(),
          end_time: c.end.trim(),
          title: c.title.trim() || `Clip ${clips.indexOf(c) + 1}`,
          duration_seconds: 0,
          hook_text: '',
          description: '',
          virality_score: 0,
        })),
        add_captions: captionEnabled,
        add_hook: hookEnabled,
        subtitle_language: 'id',
      }
      const { data } = await api.processManual(payload)
      navigate(`/dashboard/studio/${data.task_id}/processing`)
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || 'Failed to start processing'
      setError(msg)
    } finally {
      setIsProcessing(false)
    }
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      {/* ── Fixed Header ── */}
      <header className="flex items-center gap-3 px-4 sm:px-6 lg:px-8 py-4 border-b border-zinc-800">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
        >
          <ArrowLeft size={20} />
        </button>
        <h1 className="text-lg font-bold text-white sm:text-xl">Manual Clip Mode</h1>
      </header>

      {/* ── Scrollable Content ── */}
      <main className="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 py-4">
        <div className="max-w-3xl mx-auto space-y-4">
          {/* Instructions */}
          <p className="text-xs text-zinc-500 leading-relaxed">
            Define your own clip time ranges. Format: HH:MM:SS, MM:SS, or SS. Captions & hooks still use AI.
          </p>

          {/* YouTube URL */}
          <div className="bg-zinc-900 rounded-xl border border-zinc-800 p-4">
            <label className="block text-xs font-bold text-zinc-300 mb-1.5">YouTube URL</label>
            <input
              type="text"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="Paste YouTube link..."
              className="w-full h-9 px-3 rounded-lg bg-zinc-950 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            />
          </div>

          {/* Clip Time Ranges */}
          <div>
            <h2 className="text-xs font-bold text-zinc-300 mb-3">Clip Time Ranges</h2>
            <div className="space-y-3">
              {clips.map((clip, i) => (
                <ClipRow
                  key={i}
                  index={i + 1}
                  start={clip.start}
                  end={clip.end}
                  title={clip.title}
                  onChange={updateClip}
                  onRemove={() => removeClip(i)}
                />
              ))}
              <div id="clip-list-end" />
            </div>

            <button
              type="button"
              onClick={addClip}
              className="w-full mt-3 py-2.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white text-xs font-medium transition-colors flex items-center justify-center gap-1.5"
            >
              <Plus size={14} />
              Add Clip
            </button>
          </div>

          {/* Enhancements */}
          <div className="bg-zinc-900 rounded-xl border border-zinc-800">
            <p className="px-4 pt-3 pb-1 text-xs font-bold text-zinc-300 uppercase tracking-wider">
              Enhancements
            </p>
            <Toggle
              label="Add Captions"
              icon={MessageSquareText}
              checked={captionEnabled}
              onChange={() => setCaptionEnabled((v) => !v)}
            />
            <div className="mx-4 border-t border-zinc-800" />
            <Toggle
              label="Add Hook Text"
              icon={Anchor}
              checked={hookEnabled}
              onChange={() => setHookEnabled((v) => !v)}
            />
          </div>

          {error && (
            <p className="text-xs text-red-400 text-center">{error}</p>
          )}

          {/* Process button */}
          <button
            type="button"
            onClick={handleProcess}
            disabled={isProcessing}
            className="w-full py-3.5 px-4 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:bg-zinc-700 disabled:cursor-not-allowed text-white text-sm font-bold transition-colors shadow-lg shadow-blue-600/20 flex items-center justify-center gap-2"
          >
            {isProcessing ? <LoaderCircle size={18} className="animate-spin" /> : '🎬'}
            {isProcessing ? 'Starting...' : 'Process Manual Clips'}
          </button>
        </div>
      </main>
    </div>
  )
}
