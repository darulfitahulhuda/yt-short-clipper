import { useState, useEffect } from 'react'
import { X, LoaderCircle } from 'lucide-react'
import api from '../services/api'

export default function TokenUsageModal({ isOpen, onClose, taskId }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!isOpen || !taskId) return
    setLoading(true); setError(null)
    api.getStatus(taskId)
      .then(({ data: d }) => setData(d.token_usage || d))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [isOpen, taskId])

  if (!isOpen) return null

  const usage = data || {}
  const sections = [
    { label: 'GPT Input Tokens', value: usage.gpt_input ?? '—', icon: '📥' },
    { label: 'GPT Output Tokens', value: usage.gpt_output ?? '—', icon: '📤' },
    { label: 'Whisper Audio (sec)', value: usage.whisper_seconds ?? '—', icon: '🎤' },
    { label: 'TTS Characters', value: usage.tts_chars ?? '—', icon: '🔊' },
  ]

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={onClose}>
      <div className="bg-zinc-900 border border-zinc-700 rounded-2xl shadow-2xl w-full max-w-sm mx-4" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between p-5 border-b border-zinc-800">
          <h2 className="text-base font-bold text-white">🔢 Token Usage</h2>
          <button type="button" onClick={onClose} className="p-1 rounded-lg text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800"><X size={18} /></button>
        </div>
        <div className="p-5 space-y-3">
          {loading ? (
            <div className="flex items-center justify-center py-8"><LoaderCircle size={20} className="animate-spin text-zinc-500" /></div>
          ) : error ? (
            <p className="text-xs text-red-400 text-center">{error}</p>
          ) : (
            sections.map((s) => (
              <div key={s.label} className="flex items-center justify-between bg-zinc-800 rounded-lg px-4 py-3">
                <span className="text-xs text-zinc-400">{s.icon} {s.label}</span>
                <span className="text-sm font-bold text-zinc-200">{s.value}</span>
              </div>
            ))
          )}
        </div>
        <div className="p-5 border-t border-zinc-800">
          <button type="button" onClick={onClose} className="w-full py-2.5 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm font-medium">Close</button>
        </div>
      </div>
    </div>
  )
}
