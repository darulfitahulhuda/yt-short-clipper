import { useState } from 'react'
import {
  ArrowLeft,
  MessageSquareText,
  Anchor,
  Mic,
  X,
  CheckCircle2,
  Circle,
} from 'lucide-react'

const MOCK_HIGHLIGHTS = [
  {
    id: 1,
    rank: 1,
    title: 'Sindiran Tajam Olahraga di Indonesia',
    viralityScore: 9,
    viralTier: '🔥',
    viralScore100: 88,
    hookText: 'Kita semua tahu, olahraga di Indonesia tuh...',
    transcriptText:
      'Jadi begini, olahraga di Indonesia itu selalu jadi bahan perbincangan hangat. Mulai dari prestasi yang naik turun, sampai kontroversi yang nggak ada habisnya. Yang paling baru, kita lihat sendiri bagaimana atlet-atlet kita berjuang di kancah internasional tapi kadang kurang didukung dari segi pembinaan dan fasilitas. Ini ironis banget sebenarnya.',
    startTime: '00:14:03',
    endTime: '00:14:41',
    durationSeconds: 38,
    checked: true,
  },
  {
    id: 2,
    rank: 2,
    title: 'Reaksi Publik Soal Keputusan Kontroversial',
    viralityScore: 6,
    viralTier: '⚡',
    viralScore100: 62,
    hookText: 'Publik langsung bereaksi keras begitu keputusan itu diumumkan...',
    transcriptText:
      'Reaksi publik nggak main-main. Dalam hitungan menit, media sosial langsung dibanjiri komentar-komentar pedas. Banyak yang mempertanyakan dasar pengambilan keputusan tersebut. Apakah sudah melalui kajian yang matang? Atau hanya berdasarkan kepentingan sesaat? Ini yang jadi pertanyaan besar banyak orang.',
    startTime: '00:21:15',
    endTime: '00:21:44',
    durationSeconds: 29,
    checked: true,
  },
  {
    id: 3,
    rank: 3,
    title: 'Momen Tak Terduga yang Bikin Ngakak',
    viralityScore: 4,
    viralTier: '📉',
    viralScore100: 41,
    hookText: 'Nggak ada yang nyangka kalau ini bakal terjadi...',
    transcriptText:
      'Suasana yang awalnya serius mendadak berubah jadi kocak. Semua orang yang ada di lokasi langsung tertawa terbahak-bahak. Bahkan yang biasanya serius pun ikut ketawa. Momen-momen kayak gini yang bikin acara jadi lebih hidup dan berkesan. Nggak rugi kita nonton sampai akhir.',
    startTime: '00:35:50',
    endTime: '00:36:12',
    durationSeconds: 22,
    checked: false,
  },
]

function ViralityBadge({ score, tier, score100 }) {
  let color, emoji, label
  if (score >= 7) {
    color = '#27ae60'
    emoji = '🔥'
    label = 'Strong'
  } else if (score >= 5) {
    color = '#f39c12'
    emoji = '⚡'
    label = 'Medium'
  } else if (score > 0) {
    color = '#e74c3c'
    emoji = '📉'
    label = 'Low'
  } else {
    color = '#6b7280'
    emoji = '❓'
    label = 'Unknown'
  }

  return (
    <div className="flex items-center gap-1.5 text-xs font-bold" style={{ color }}>
      <span>{emoji} {score}/10</span>
      {tier && (
        <span className="text-[10px] px-1.5 py-0.5 rounded" style={{ background: `${color}20`, color }}>
          {tier} {score100}
        </span>
      )}
      <span className="text-[10px] opacity-70 font-medium">{label}</span>
    </div>
  )
}

function ToggleSwitch({ label, icon: Icon, checked, onChange }) {
  return (
    <div className="flex items-center justify-between py-2.5 px-4 first:pt-3 last:pb-3">
      <div className="flex items-center gap-2.5">
        <Icon size={18} className="text-gray-400" />
        <span className="text-sm font-medium text-gray-200">{label}</span>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={onChange}
        className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full border-2 border-transparent transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 focus:ring-offset-gray-900 ${
          checked ? 'bg-indigo-600' : 'bg-gray-600'
        }`}
      >
        <span
          className={`pointer-events-none inline-block h-4 w-4 rounded-full bg-white shadow-sm ring-0 transition-transform ${
            checked ? 'translate-x-4' : 'translate-x-0'
          }`}
        />
      </button>
    </div>
  )
}

function HighlightCard({ highlight, index, onToggle, onAttach, onClear, attachedFile }) {
  const startDisplay = highlight.startTime
  const endDisplay = highlight.endTime

  return (
    <div className="bg-gray-800 rounded-xl border border-gray-700 overflow-hidden">
      <div className="p-4">
        <div className="flex items-start justify-between mb-3">
          <div className="flex items-center gap-3">
            <button type="button" onClick={() => onToggle(highlight.id)} className="mt-0.5">
              {highlight.checked ? (
                <CheckCircle2 size={22} className="text-indigo-500" />
              ) : (
                <Circle size={22} className="text-gray-500 hover:text-gray-300 transition-colors" />
              )}
            </button>
            <div>
              <h3 className="text-sm font-bold text-white leading-tight">
                #{highlight.rank} {highlight.title}
              </h3>
            </div>
          </div>
          <ViralityBadge
            score={highlight.viralityScore}
            tier={highlight.viralTier}
            score100={highlight.viralScore100}
          />
        </div>

        {highlight.hookText && (
          <div className="flex items-start gap-2 mb-2.5">
            <span className="text-yellow-400 mt-0.5 text-sm">🪝</span>
            <p className="text-sm font-semibold text-yellow-400">{highlight.hookText}</p>
          </div>
        )}

        <div className="bg-gray-900/80 rounded-lg px-3.5 py-3 mb-3 border border-gray-700/50">
          <p className="text-[11px] font-semibold text-gray-400 mb-1.5">💬 Isi Percakapan:</p>
          <p className="text-xs text-gray-300 leading-relaxed">{highlight.transcriptText}</p>
        </div>

        <div className="flex items-center gap-1.5 text-xs text-gray-400 mb-3">
          <span>⏱️</span>
          <span>
            {startDisplay} → {endDisplay} ({highlight.durationSeconds}s)
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onAttach(highlight.id)}
            className={`flex-1 flex items-center justify-center gap-2 py-2 px-3 rounded-lg text-xs font-bold transition-colors ${
              attachedFile
                ? 'bg-emerald-600 hover:bg-emerald-700 text-white'
                : 'bg-purple-700 hover:bg-purple-800 text-white'
            }`}
          >
            <Mic size={14} />
            {attachedFile || 'Attach MP3'}
          </button>
          <button
            type="button"
            onClick={() => onClear(highlight.id)}
            className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-700 transition-colors"
          >
            <X size={16} />
          </button>
        </div>
      </div>
    </div>
  )
}

export default function HighlightSelectionPage() {
  const [highlights, setHighlights] = useState(MOCK_HIGHLIGHTS)
  const [captionEnabled, setCaptionEnabled] = useState(false)
  const [hookEnabled, setHookEnabled] = useState(false)
  const [attachedFiles, setAttachedFiles] = useState({})

  function toggleHighlight(id) {
    setHighlights((prev) =>
      prev.map((h) => (h.id === id ? { ...h, checked: !h.checked } : h))
    )
  }

  function selectAll() {
    setHighlights((prev) => prev.map((h) => ({ ...h, checked: true })))
  }

  function deselectAll() {
    setHighlights((prev) => prev.map((h) => ({ ...h, checked: false })))
  }

  function handleAttach(id) {
    const name = prompt('Enter MP3 filename (mock):', `hook_audio_${id}.mp3`)
    if (name) {
      setAttachedFiles((prev) => ({ ...prev, [id]: name }))
    }
  }

  function handleClear(id) {
    setAttachedFiles((prev) => {
      const next = { ...prev }
      delete next[id]
      return next
    })
  }

  function handleProcess() {
    const selected = highlights.filter((h) => h.checked)
    const enhancements = []
    if (captionEnabled) enhancements.push('Captions')
    if (hookEnabled) enhancements.push('Hook Text')
    alert(
      `Processing ${selected.length} clip(s)\nEnhancements: ${enhancements.join(' + ') || 'None'}\n\n(Backend not connected — this is UI mock)`
    )
  }

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100 font-['Inter',system-ui,sans-serif]">
      <div className="mx-auto max-w-3xl px-4 py-5 sm:px-6 lg:px-8">
        {/* ── Header ── */}
        <div className="mb-1">
          <button
            type="button"
            className="inline-flex items-center gap-2 text-sm text-gray-400 hover:text-white transition-colors mb-2"
          >
            <ArrowLeft size={18} />
            <span className="font-medium">Back</span>
          </button>
          <h1 className="text-xl font-bold text-white sm:text-2xl">Select Highlights</h1>
          <p className="text-sm text-gray-400 mt-0.5">
            Select which highlights you want to process into short videos
          </p>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-2 text-[11px]">
            <span className="text-gray-500 font-medium">Virality Score:</span>
            <span className="text-emerald-500">🔥 7-10 High</span>
            <span className="text-amber-500">⚡ 5-6 Medium</span>
            <span className="text-red-400">📉 1-4 Low</span>
          </div>
        </div>

        {/* ── Enhancements Panel ── */}
        <div className="bg-gray-800/80 rounded-xl border border-gray-700/60 mb-4">
          <p className="px-4 pt-3 pb-1 text-xs font-bold text-gray-300 uppercase tracking-wider">
            Enhancements
          </p>
          <ToggleSwitch
            label="Add Captions"
            icon={MessageSquareText}
            checked={captionEnabled}
            onChange={() => setCaptionEnabled((v) => !v)}
          />
          <div className="mx-4 border-t border-gray-700/40" />
          <ToggleSwitch
            label="Add Hook Text"
            icon={Anchor}
            checked={hookEnabled}
            onChange={() => setHookEnabled((v) => !v)}
          />
        </div>

        {/* ── Highlights List ── */}
        <div className="space-y-3 mb-4">
          {highlights.map((h, i) => (
            <HighlightCard
              key={h.id}
              highlight={h}
              index={i}
              onToggle={toggleHighlight}
              onAttach={handleAttach}
              onClear={handleClear}
              attachedFile={attachedFiles[h.id] || null}
            />
          ))}
        </div>

        {/* ── Bottom Action Bar ── */}
        <div className="space-y-3 pb-6">
          <div className="flex gap-3">
            <button
              type="button"
              onClick={selectAll}
              className="flex-1 py-2.5 px-4 rounded-lg text-sm font-semibold bg-gray-700 hover:bg-gray-600 text-gray-200 transition-colors"
            >
              ✓ Select All
            </button>
            <button
              type="button"
              onClick={deselectAll}
              className="flex-1 py-2.5 px-4 rounded-lg text-sm font-semibold bg-gray-700 hover:bg-gray-600 text-gray-200 transition-colors"
            >
              ✕ Deselect All
            </button>
          </div>
          <button
            type="button"
            onClick={handleProcess}
            className="w-full py-3 px-4 rounded-xl text-sm font-bold bg-blue-600 hover:bg-blue-700 text-white transition-colors shadow-lg shadow-blue-600/20"
          >
            🎬 Process Selected Clips
          </button>
        </div>
      </div>
    </div>
  )
}
