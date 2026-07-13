import { useState, useEffect, useRef, useCallback, useMemo, memo } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { ArrowLeft, Settings, Crop, Type, Subtitles, Download, LoaderCircle, Check } from 'lucide-react'
import api from '../services/api'
import VideoTimeline from './VideoTimeline'
import InteractiveTranscript from './InteractiveTranscript'
import TransportControls from './TransportControls'
import CanvasOverlay from './CanvasOverlay'
import useKeyboardShortcuts from '../hooks/useKeyboardShortcuts'
import { useRender } from '../contexts/RenderContext'

// ── Timer sub-component: throttled, isolated — no parent re-render ──
const TimerDisplay = memo(function TimerDisplay({ videoRef }) {
  const [, force] = useState(0)
  const raf = useRef(null)

  useEffect(() => {
    function tick() {
      force(n => n + 1)
      raf.current = requestAnimationFrame(tick)
    }

    raf.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf.current)
  }, [])

  const t = videoRef?.current?.currentTime ?? 0
  const d = videoRef?.current?.duration ?? 0
  const fmt = (s) => {
    if (!s || isNaN(s)) return '00:00.00'
    const m = Math.floor(s / 60)
    const sec = (s % 60).toFixed(2)
    return `${String(m).padStart(2, '0')}:${String(sec).padStart(5, '0')}`
  }
  return (
    <span className="text-[10px] font-mono text-zinc-500 tabular-nums">
      {fmt(t)} / {fmt(d)}
    </span>
  )
})

function fmt(s) {
  if (!s || isNaN(s)) return '00:00.00'
  const m = Math.floor(s / 60)
  const sec = (s % 60).toFixed(2)
  return `${String(m).padStart(2, '0')}:${sec.padStart(5, '0')}`
}

// ── Inspector panel — tabbed, reference-style ──────────────────────
function basename(p) { return typeof p === 'string' ? p.split('/').pop() : (p?.name || '') }

const InspectorPanel = memo(function InspectorPanel({
  crop, setCrop,
  fontOverride, setFontOverride,
  hookText, setHookText,
  captionsEnabled, setCaptionsEnabled,
  captionStyle, setCaptionStyle,
  startTrim, endTrim,
  rendering, error,
  isAutoFraming, onAutoFrame,
  panSegments, setPanSegments,
  currentTime, duration,
  onSeek,
  onSavePan,
  hookPosition,
  thumbnailMode, setThumbnailMode,
  thumbnailTime, setThumbnailTime,
  thumbnailImage, setThumbnailImage,
  voiceHookType, setVoiceHookType,
  voiceHookText, setVoiceHookText,
  voiceHookAudio, setVoiceHookAudio,
  voiceHookFileName,
  isGeneratingVoice, onGenerateVoice,
  onThumbnailTimeSave,
  trendingAudio, trendingFileName, trendingVolume, setTrendingVolume,
  trendingDucking, setTrendingDucking, onTrendingUpload, onTrendingClear,
  trendingUploading,
}) {
  const [activeTab, setActiveTab] = useState('layout')
  const tabs = [
    { key: 'layout', label: 'Layout' },
    { key: 'text', label: 'Text' },
    { key: 'captions', label: 'Captions' },
    { key: 'audio', label: 'Audio' },
    { key: 'thumbnail', label: 'Thumbnail' },
    { key: 'export', label: 'Export' },
  ]

  return (
    <div className="h-full flex flex-col bg-zinc-950/80">
      {/* ── Tab bar — matching reference styling ── */}
      <div className="flex border-b border-zinc-800/60 shrink-0">
        {tabs.map(t => (
          <button key={t.key} onClick={() => setActiveTab(t.key)}
            className={`flex-1 py-2.5 text-[11px] font-semibold transition-all border-b-2 ${activeTab === t.key
              ? 'border-indigo-500 text-indigo-300 bg-indigo-500/5'
              : 'border-transparent text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800/30'
              }`}>
            {t.label}
          </button>
        ))}
      </div>

      {/* ── Scrollable content area ── */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">

        {/* ════════════ LAYOUT TAB ════════════ */}
        {activeTab === 'layout' && (
          <>
            {/* Aspect Ratio */}
            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Aspect Ratio</label>
              <div className="flex gap-2">
                {['9:16', '16:9'].map(r => (
                  <button key={r} disabled={rendering} onClick={() => setCrop(r)}
                    className={`flex-1 py-2 rounded-lg text-xs font-semibold border transition-all ${crop === r
                      ? 'bg-indigo-600/20 border-indigo-500 text-indigo-300'
                      : 'border-zinc-800 text-zinc-500 hover:border-zinc-700'
                      } disabled:opacity-40`}>{r}</button>
                ))}
              </div>
            </div>

            {/* Auto Frame */}
            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Auto Frame</label>
              <button disabled={isAutoFraming} onClick={onAutoFrame}
                className="w-full py-2 rounded-lg text-xs font-semibold border transition-all disabled:opacity-40 bg-indigo-600/20 border-indigo-500 text-indigo-300 hover:bg-indigo-600/30">
                {isAutoFraming ? 'Analyzing…' : '🎯 MediaPipe'}
              </button>
            </div>

            {/* Pan Segments */}
            {panSegments.length > 0 && (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Pan Segments</label>
                  <span className="text-[8px] text-zinc-600">Auto-saved</span>
                </div>
                <div className="space-y-1.5 scrollbar-thin scrollbar-thumb-zinc-800">
                  {panSegments.map((seg, i) => {
                    const isActive = currentTime >= seg.start && currentTime <= (seg.end === Infinity ? duration : seg.end)
                    return (
                      <div key={i}
                        onClick={() => onSeek?.(seg.start)}
                        className={`cursor-pointer p-2 rounded-lg border transition-all ${isActive ? 'bg-indigo-600/10 border-indigo-500/40' : 'bg-zinc-900/50 border-zinc-800/40 hover:border-zinc-600'}`}>
                        <div className="flex items-center justify-between mb-1 pointer-events-none">
                          <span className="text-[8px] font-mono text-zinc-500">{fmt(seg.start)}–{seg.end === Infinity ? 'end' : fmt(seg.end)}</span>
                          <span className="text-[9px] font-semibold text-zinc-400">{seg.posX}%</span>
                        </div>
                        <input type="range" min="0" max="100" step="1" value={seg.posX}
                          onMouseDown={e => e.stopPropagation()}
                          onChange={(e) => {
                            const val = parseFloat(e.target.value);
                            setPanSegments(prev => { const next = prev.map((s, j) => j === i ? { ...s, posX: val } : s); return next });
                          }}
                          onMouseUp={() => onSavePan?.()}
                          onTouchEnd={() => onSavePan?.()}
                          className="w-full h-1 appearance-none bg-zinc-700 rounded-full accent-indigo-500 cursor-pointer pointer-events-auto" />
                      </div>
                    )
                  })}
                </div>
              </div>
            )}
          </>
        )}

        {/* ════════════ TEXT TAB ════════════ */}
        {activeTab === 'text' && (
          <>
            {/* Hook text */}
            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Hook Overlay</label>
              <textarea value={hookText} disabled={rendering} onChange={e => setHookText(e.target.value)}
                rows={3} maxLength={150} placeholder="Custom hook text (optional)..."
                className="w-full resize-none px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-xs text-zinc-200 focus:outline-none focus:border-zinc-600 transition-colors disabled:opacity-40" />
              <p className="text-[9px] text-zinc-600">Appears for first 5s of trim window. Drag on canvas to position.</p>
            </div>

            {/* Font override */}
            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Font Family</label>
              <input type="text" value={fontOverride} disabled={rendering} onChange={e => setFontOverride(e.target.value)}
                className="w-full h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-800 text-xs text-zinc-200 focus:outline-none focus:border-zinc-600 transition-colors disabled:opacity-40" />
            </div>

            {/* Hook position display */}
            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Hook Position</label>
              <div className="grid grid-cols-2 gap-2">
                <div className="p-2 rounded-lg bg-zinc-900/60 border border-zinc-800/40">
                  <span className="text-[8px] text-zinc-600 block">X</span>
                  <span className="text-xs font-mono text-zinc-300">{(hookPosition?.x ?? 50).toFixed(0)}%</span>
                </div>
                <div className="p-2 rounded-lg bg-zinc-900/60 border border-zinc-800/40">
                  <span className="text-[8px] text-zinc-600 block">Y</span>
                  <span className="text-xs font-mono text-zinc-300">{(hookPosition?.y ?? 15).toFixed(0)}%</span>
                </div>
              </div>
            </div>
          </>
        )}

        {/* ════════════ CAPTIONS TAB ════════════ */}
        {activeTab === 'captions' && (
          <>
            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Captions</label>
              <div className="flex items-center gap-3">
                <button disabled={rendering} onClick={() => setCaptionsEnabled(!captionsEnabled)}
                  className={`px-4 py-1.5 rounded-lg text-xs font-semibold border transition-all ${captionsEnabled
                    ? 'bg-indigo-600/20 border-indigo-500 text-indigo-300'
                    : 'border-zinc-800 text-zinc-500'
                    } disabled:opacity-40`}>
                  {captionsEnabled ? 'Visible' : 'Hidden'}
                </button>
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Style</label>
              <select value={captionStyle} disabled={rendering} onChange={e => setCaptionStyle(e.target.value)}
                className="w-full h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-800 text-xs text-zinc-200 focus:outline-none focus:border-zinc-600 appearance-none disabled:opacity-40">
                {['mrbeast', 'capcut', 'minimal', 'neon'].map(s => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Font Override</label>
              <input type="text" value={fontOverride} disabled={rendering} onChange={e => setFontOverride(e.target.value)}
                className="w-full h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-800 text-xs text-zinc-200 focus:outline-none focus:border-zinc-600 transition-colors disabled:opacity-40" />
            </div>
          </>
        )}

        {/* ════════════ THUMBNAIL TAB ════════════ */}
        {activeTab === 'thumbnail' && (
          <>
            {/* Thumbnail mode selector */}
            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Thumbnail Image</label>
              <div className="flex gap-2">
                {[{ key: 'frame', label: 'From Video' }, { key: 'custom', label: 'Upload' }].map(opt => (
                  <button key={opt.key} onClick={() => setThumbnailMode(opt.key)}
                    className={`flex-1 py-2 rounded-lg text-xs font-semibold border transition-all ${thumbnailMode === opt.key
                        ? 'bg-indigo-600/20 border-indigo-500 text-indigo-300'
                        : 'border-zinc-800 text-zinc-500 hover:border-zinc-700'
                      }`}>{opt.label}</button>
                ))}
              </div>
            </div>

            {thumbnailMode === 'frame' && (
              <div className="space-y-1.5">
                <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Frame Position</label>
                <input type="range" min="0" max={Math.floor(duration) || 60} step="1" value={thumbnailTime}
                  onChange={e => { setThumbnailTime(parseFloat(e.target.value)); onThumbnailTimeSave?.(parseFloat(e.target.value)) }}
                  className="w-full h-1 appearance-none bg-zinc-700 rounded-full accent-indigo-500 cursor-pointer" />
                <div className="flex justify-between text-[9px] font-mono text-zinc-600">
                  <span>{fmt(0)}</span>
                  <span className="text-zinc-400">{fmt(thumbnailTime)}</span>
                  <span>{fmt(duration)}</span>
                </div>
              </div>
            )}

            {thumbnailMode === 'custom' && (
              <div className="space-y-1.5">
                <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Upload Image</label>
                <input type="file" accept="image/png,image/jpeg"
                  onChange={e => {
                    const file = e.target.files?.[0]
                    if (file) setThumbnailImage(file)
                  }}
                  className="w-full text-xs text-zinc-400 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-indigo-600/20 file:text-indigo-300 hover:file:bg-indigo-600/30 cursor-pointer" />
                {thumbnailImage && (
                  <p className="text-[9px] text-zinc-500 truncate">{thumbnailImage.name}</p>
                )}
              </div>
            )}

            {/* Voice Hook */}
            <div className="border-t border-zinc-800/40 pt-3 space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Voice Hook Audio</label>
              <div className="flex gap-2">
                {[
                  { key: 'none', label: 'None' },
                  { key: 'tts', label: 'AI TTS' },
                  { key: 'upload', label: 'Upload' },
                ].map(opt => (
                  <button key={opt.key} onClick={() => setVoiceHookType(opt.key)}
                    className={`flex-1 py-2 rounded-lg text-xs font-semibold border transition-all ${voiceHookType === opt.key
                        ? 'bg-indigo-600/20 border-indigo-500 text-indigo-300'
                        : 'border-zinc-800 text-zinc-500 hover:border-zinc-700'
                      }`}>{opt.label}</button>
                ))}
              </div>
            </div>

            {voiceHookType === 'tts' && (
              <div className="space-y-1.5">
                <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">TTS Text</label>
                <textarea value={voiceHookText} onChange={e => setVoiceHookText(e.target.value)}
                  rows={3} maxLength={200} placeholder="AI will speak this text as a voice hook..."
                  className="w-full resize-none px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-xs text-zinc-200 focus:outline-none focus:border-zinc-600 transition-colors" />
                <button disabled={isGeneratingVoice || !voiceHookText.trim()} onClick={() => onGenerateVoice?.(voiceHookText)}
                  className="w-full py-2 rounded-lg text-xs font-semibold border bg-indigo-600/20 border-indigo-500 text-indigo-300 hover:bg-indigo-600/30 transition-all disabled:opacity-40">
                  {isGeneratingVoice ? 'Generating…' : '🤖 Generate Voice Hook'}
                </button>
              </div>
            )}

            {voiceHookType === 'upload' && (
              <div className="space-y-1.5">
                <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Upload Audio</label>
                <input type="file" accept="audio/mp3,audio/wav,audio/mpeg"
                  onChange={async e => {
                    const file = e.target.files?.[0]
                    if (!file) return
                    onGenerateVoice?.(file)
                  }}
                  className="w-full text-xs text-zinc-400 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-indigo-600/20 file:text-indigo-300 hover:file:bg-indigo-600/30 cursor-pointer disabled:opacity-40" />
                {voiceHookFileName && (
                  <div className="flex items-center justify-between bg-zinc-900/60 border border-zinc-800/40 rounded-lg px-3 py-2">
                    <span className="text-[10px] text-zinc-300 truncate flex-1">{voiceHookFileName}</span>
                    <button onClick={() => { setVoiceHookFileName(''); setVoiceHookType('none') }}
                      className="text-zinc-600 hover:text-red-400 transition-colors ml-2 p-0.5">✕</button>
                  </div>
                )}
              </div>
            )}
          </>
        )}

        {/* ════════════ EXPORT TAB ════════════ */}
        {activeTab === 'audio' && (
          <>
            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Trending Audio</label>
              <p className="text-[10px] text-zinc-600 leading-relaxed mb-2">
                Overlay a trending track under your speech — the #1 For-You-Page lever. Mix is ducked automatically while someone talks.
              </p>

              {trendingFileName ? (
                <div className="flex items-center justify-between gap-2 p-2 rounded-lg bg-zinc-900/60 border border-zinc-800/40">
                  <span className="text-[10px] text-zinc-300 truncate flex-1">🎵 {trendingFileName}</span>
                  <button onClick={onTrendingClear}
                    className="text-[10px] text-rose-400 hover:text-rose-300 shrink-0">Remove</button>
                </div>
              ) : (
                <label className={`block w-full text-center py-2.5 rounded-lg border border-dashed border-zinc-700 hover:border-indigo-500 text-[11px] text-zinc-400 hover:text-indigo-300 cursor-pointer transition-colors ${trendingUploading ? 'opacity-50 pointer-events-none' : ''}`}>
                  {trendingUploading ? 'Uploading…' : '+ Upload Trending Audio'}
                  <input type="file" accept="audio/*" className="hidden" onChange={onTrendingUpload} disabled={trendingUploading} />
                </label>
              )}
            </div>

            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Mix Volume: {Math.round(trendingVolume * 100)}%</label>
              <input type="range" min="0" max="0.4" step="0.01" value={trendingVolume}
                onChange={e => setTrendingVolume(parseFloat(e.target.value))}
                className="w-full h-1.5 accent-indigo-500" />
            </div>

            <div className="flex items-center justify-between">
              <label className="text-[10px] font-semibold text-zinc-400">Duck during speech</label>
              <button type="button" onClick={() => setTrendingDucking(!trendingDucking)}
                className={`relative w-9 h-5 rounded-full transition-colors ${trendingDucking ? 'bg-indigo-600' : 'bg-zinc-700'}`}>
                <span className={`absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white transition-transform ${trendingDucking ? 'translate-x-4' : ''}`} />
              </button>
            </div>
          </>
        )}

        {activeTab === 'export' && (
          <>
            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Render Preview</label>
              <pre className="text-[9px] text-zinc-500 font-mono bg-zinc-900 rounded-lg p-3 overflow-x-auto border border-zinc-800/40">
                {`{
  "trim_start": ${startTrim.toFixed(1)},
  "trim_end": ${endTrim.toFixed(1)},
  "aspect_ratio": "${crop}",
  "hook_text": "${hookText.replace(/"/g, '\\"')}",
  "captions": ${captionsEnabled}
}`}
              </pre>
            </div>

            <div className="space-y-1.5">
              <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Trim Range</label>
              <div className="grid grid-cols-2 gap-2">
                <div className="p-2 rounded-lg bg-zinc-900/60 border border-zinc-800/40">
                  <span className="text-[8px] text-zinc-600 block">Start</span>
                  <span className="text-xs font-mono text-zinc-300">{fmt(startTrim)}</span>
                </div>
                <div className="p-2 rounded-lg bg-zinc-900/60 border border-zinc-800/40">
                  <span className="text-[8px] text-zinc-600 block">End</span>
                  <span className="text-xs font-mono text-zinc-300">{fmt(endTrim)}</span>
                </div>
              </div>
            </div>

            {error && <p className="text-xs text-red-400">{error}</p>}
          </>
        )}

      </div>
    </div>
  )
})

const VideoTimelineNoMemo = VideoTimeline

export default function VideoStudioEditor() {
  const { sessionId, clipId } = useParams()
  const navigate = useNavigate()
  const playerRef = useRef(null)
  const currentTimeRef = useRef(0)

  const [error, setError] = useState('')
  const [videoError, setVideoError] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [duration, setDuration] = useState(0)
  const [startTrim, setStartTrim] = useState(0)
  const [endTrim, setEndTrim] = useState(60)
  const [crop, setCrop] = useState('9:16')
  const [hookText, setHookText] = useState('')
  const [captionsEnabled, setCaptionsEnabled] = useState(true)
  const [captionStyle, setCaptionStyle] = useState('mrbeast')
  const [fontOverride, setFontOverride] = useState('Montserrat Black')
  const [currentTime, setCurrentTime] = useState(0)
  const [isExporting, setIsExporting] = useState(false)
  const [transcriptBlocks, setTranscriptBlocks] = useState([])
  const [isTranscribing, setIsTranscribing] = useState(false)
  const [playbackRate, setPlaybackRate] = useState(1)

  // ── Settings from backend (caption/hook style) ─────────────────
  const [captionSettings, setCaptionSettings] = useState({})
  const [hookSettings, setHookSettings] = useState({})

  useEffect(() => {
    api.getSettings().then(({ data }) => {
      const s = data?.settings || data || {}
      if (s.caption_style) setCaptionSettings(s.caption_style)
      if (s.hook_style) setHookSettings(s.hook_style)
    }).catch(() => {})
  }, [])

  // Derive full caption/hook style defaulting inline for live preview
  const resolvedCaptionStyle = useMemo(() => ({
    font: captionSettings.font || 'Impact',
    font_size: captionSettings.font_size || 130,
    color: captionSettings.color || '#ffffff',
    background_color: captionSettings.background_color || '#000000',
    background_opacity: captionSettings.background_opacity ?? 0.45,
    animation: captionSettings.animation || 'highlight',
    chunk_size: captionSettings.chunk_size || 3,
    position_x: captionSettings.position_x ?? 0.5,
    position_y: captionSettings.position_y ?? 0.85,
  }), [captionSettings])

  const resolvedHookStyle = useMemo(() => ({
    font: hookSettings.font || 'Impact',
    font_size: hookSettings.font_size || 90,
    font_color: hookSettings.font_color || '#ffffff',
    bg_enabled: hookSettings.bg_enabled ?? true,
    bg_color: hookSettings.bg_color || '#000000',
    bg_opacity: hookSettings.bg_opacity ?? 0.6,
    stroke_enabled: hookSettings.stroke_enabled ?? false,
    stroke_color: hookSettings.stroke_color || '#000000',
    position_x: hookSettings.position_x ?? 0.5,
    position_y: hookSettings.position_y ?? 0.15,
    animation: hookSettings.animation || 'fade',
  }), [hookSettings])

  // ── Draggable hook position (% of video container) ─────────────
  const [hookPosition, setHookPosition] = useState({ x: 50, y: 15 })

  // ── Thumbnail & Voice Hook ─────────────────────────────────────
  const [thumbnailMode, setThumbnailMode] = useState('frame')
  const [thumbnailTime, setThumbnailTime] = useState(0)
  const [thumbnailImage, setThumbnailImage] = useState(null)
  const [voiceHookType, setVoiceHookType] = useState('none')
  const [voiceHookText, setVoiceHookText] = useState('')
  const [voiceHookAudio, setVoiceHookAudio] = useState(null)
  const [voiceHookFileName, setVoiceHookFileName] = useState('')

  // ── Trending audio overlay (FYP lever) ───────────────────────────
  const [trendingAudio, setTrendingAudio] = useState('')        // abs path on server
  const [trendingFileName, setTrendingFileName] = useState('')
  const [trendingVolume, setTrendingVolume] = useState(0.10)
  const [trendingDucking, setTrendingDucking] = useState(true)
  const [trendingUploading, setTrendingUploading] = useState(false)

  const handleTrendingUpload = useCallback(async (e) => {
    const file = e.target.files?.[0]
    if (!file || !sessionId) return
    setTrendingUploading(true)
    try {
      const fd = new FormData()
      fd.append('file', file)
      const resp = await fetch(
        `http://localhost:8000/api/sessions/${sessionId}/trending-audio`,
        { method: 'POST', body: fd }
      )
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const data = await resp.json()
      setTrendingAudio(data.path)
      setTrendingFileName(data.filename || file.name)
    } catch (err) {
      setError(err.message || 'Trending audio upload failed')
    } finally {
      setTrendingUploading(false)
      e.target.value = ''
    }
  }, [sessionId])

  const handleTrendingClear = useCallback(() => {
    setTrendingAudio('')
    setTrendingFileName('')
  }, [])

  // ── Pan segments ────────────────────────────────────────────────
  const [panSegments, setPanSegments] = useState([
    { start: 0, end: Infinity, posX: 50 },
  ])
  const panDragRef = useRef(null)
  const containerRef = useRef(null)

  // ── Video URL fallback chain ────────────────────────────────────
  const failedUrlsRef = useRef(new Set())
  const [videoUrlIndex, setVideoUrlIndex] = useState(0)

  const videoUrls = useMemo(() => {
    if (!sessionId || !clipId) return []
    const base = `http://localhost:8000/media/sessions/${sessionId}`
    return [
      `${base}/download/${clipId}.mp4`,             // async-downloaded clips
      `${base}/clips/${clipId}/master.mp4`,          // named clip folder
      `${base}/clips/clip_${clipId}/master.mp4`,     // legacy clip_### / master
    ]
  }, [sessionId, clipId])

  const videoUrl = videoUrls[videoUrlIndex] || ''

  // When primary URL fails, try next in chain
  const handleVideoError = useCallback(() => {
    const url = playerRef.current?.src || videoUrl
    console.error('[VideoStudio] Failed to load video:', url)
    failedUrlsRef.current.add(url)
    // Try next fallback if available
    if (videoUrlIndex < videoUrls.length - 1) {
      setVideoUrlIndex(i => i + 1)
    } else {
      setVideoError(true)
    }
  }, [videoUrl, videoUrlIndex, videoUrls.length])

  // Reset fallback chain when clipId changes
  useEffect(() => {
    failedUrlsRef.current = new Set()
    setVideoUrlIndex(0)
    setVideoError(false)
  }, [clipId])

  // ── Fetch session transcript on mount ─────────────────────────────
  useEffect(() => {
    if (!sessionId) return
    fetch(`http://localhost:8000/api/sessions/${sessionId}/transcript`)
      .then(r => r.ok ? r.json() : null)
      .then(data => {
        if (Array.isArray(data) && data.length > 0) {
          setTranscriptBlocks(data)
        }
      })
      .catch(() => { }) // silent — transcript is optional
  }, [sessionId])

  // ── Fetch pan segments + voice hook + thumbnail from session data ──
  useEffect(() => {
    if (!sessionId || !clipId) return
    fetch(`http://localhost:8000/api/sessions/${sessionId}`)
      .then(r => r.ok ? r.json() : null)
      .then(data => {
        if (!data) return
        const clip = (data.highlights || []).find(h => h.id === clipId)
        if (clip?.pan_segments?.length) {
          setPanSegments(clip.pan_segments)
        }
        if (clip?.voice_hook_type) {
          setVoiceHookType(clip.voice_hook_type)
          // If path saved, derive type showing the file
          if (clip?.voice_hook_path) {
            setVoiceHookAudio(null)
            setVoiceHookFileName(clip.voice_hook_path.split('/').pop() || 'voice_hook.mp3')
            if (!clip.voice_hook_type || clip.voice_hook_type === 'none') {
              setVoiceHookType('upload')
            }
          }
        }
        if (clip?.voice_hook_text) setVoiceHookText(clip.voice_hook_text)
        if (clip?.thumbnail_time) setThumbnailTime(clip.thumbnail_time)
        if (clip?.voice_hook_path && !clip?.voice_hook_type) {
          setVoiceHookAudio(null)
          setVoiceHookFileName(clip.voice_hook_path.split('/').pop() || 'voice_hook.mp3')
        }
      })
      .catch(() => { })
  }, [sessionId, clipId])

  async function handleTranscribe() {
    if (!sessionId) return
    setIsTranscribing(true)
    setError('')
    try {
      const resp = await fetch(
        `http://localhost:8000/api/sessions/${sessionId}/transcribe?clip_id=${clipId || ''}`,
        { method: 'POST' },
      )
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}))
        throw new Error(err.detail || `HTTP ${resp.status}`)
      }
      const data = await resp.json()
      if (Array.isArray(data.transcript)) {
        setTranscriptBlocks(data.transcript)
      }
    } catch (err) {
      setError(err.message || 'Transcription failed')
    } finally {
      setIsTranscribing(false)
    }
  }

  const [isAutoFraming, setIsAutoFraming] = useState(false)
  async function handleAutoFrame() {
    if (!sessionId || !clipId) return
    setIsAutoFraming(true)
    setError('')
    try {
      const resp = await fetch(
        `http://localhost:8000/api/sessions/${sessionId}/clips/${clipId}/autoframe`,
        { method: 'POST' },
      )
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}))
        throw new Error(err.detail || `HTTP ${resp.status}`)
      }
      const data = await resp.json()
      if (Array.isArray(data.pan_segments)) {
        setPanSegments(data.pan_segments)
      }
    } catch (err) {
      setError(err.message || 'Auto-frame failed')
    } finally {
      setIsAutoFraming(false)
    }
  }

  async function handleSavePan() {
    if (!sessionId || !clipId) return
    try {
      const resp = await fetch(
        `http://localhost:8000/api/sessions/${sessionId}/clips/${clipId}/status`,
        {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ pan_segments: panSegments }),
        },
      )
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
    } catch (err) {
      setError(err.message || 'Save failed')
    }
  }

  // ── Thumbnail / Voice Hook handlers ─────────────────────────────
  const [isGeneratingVoice, setIsGeneratingVoice] = useState(false)

  async function handleGenerateVoice(input) {
    if (!sessionId || !clipId || !input) return
    setIsGeneratingVoice(true)
    setError('')
    try {
      const form = new FormData()
      if (typeof input === 'string') {
        form.append('tts_text', input)
      } else {
        form.append('audio_file', input)
      }
      const resp = await fetch(
        `http://localhost:8000/api/sessions/${sessionId}/clips/${clipId}/voice-hook`,
        { method: 'POST', body: form },
      )
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}))
        throw new Error(err.detail || `HTTP ${resp.status}`)
      }
      // Show saved filename from response
      const result = await resp.json()
      const savedPath = result?.path || ''
      setVoiceHookFileName(savedPath.split('/').pop() || 'voice_hook.mp3')
      setVoiceHookType('upload')
      setVoiceHookAudio(null)
    } catch (err) {
      setError(err.message || 'Voice hook failed')
    } finally {
      setIsGeneratingVoice(false)
    }
  }

  async function handleThumbnailTimeSave(time) {
    if (!sessionId || !clipId) return
    try {
      const form = new FormData()
      form.append('thumbnail_time', String(time))
      await fetch(
        `http://localhost:8000/api/sessions/${sessionId}/clips/${clipId}/thumb`,
        { method: 'PATCH', body: form },
      )
    } catch { /* non-critical */ }
  }

  if (error) {
    return (
      <div className="min-h-screen bg-black text-gray-100 font-['Inter',system-ui,sans-serif] flex items-center justify-center">
        <div className="text-center">
          <p className="text-red-400 text-sm mb-3">{error}</p>
          <button onClick={() => navigate(-1)} className="text-xs text-zinc-500 hover:text-zinc-300 transition-colors">← Back</button>
        </div>
      </div>
    )
  }

  async function handleExport() {
    if (!sessionId || !clipId) return

    // ── Validation ───────────────────────────────────────────────
    if (endTrim <= startTrim) {
      setError(`Trim end (${endTrim.toFixed(1)}s) must be > trim start (${startTrim.toFixed(1)}s)`)
      return
    }
    if (endTrim - startTrim < 1) {
      setError('Clip must be at least 1 second long')
      return
    }

    setError('')

    try {
      const payload = {
        clip_id: clipId,
        trim_start: startTrim,
        trim_end: endTrim,
        aspect_ratio: crop,
        hook_text: hookText,
        hook_position_x: hookPosition.x,
        hook_position_y: hookPosition.y,
        trending_audio_path: trendingAudio || '',
        trending_audio_volume: trendingVolume,
        trending_audio_ducking: trendingDucking,
        captions_enabled: captionsEnabled,
        caption_font: captionStyle,
        font_override: fontOverride,
        caption_settings: {
          font: captionSettings.font || captionStyle || 'Inter',
          override: fontOverride,
          enabled: captionsEnabled,
          text_color: captionSettings.color || '#ffffff',
          bg_color: captionSettings.background_color || '#000000',
          font_size: captionSettings.font_size || 65,
          bg_opacity: captionSettings.background_opacity ?? 0.45,
          position_x: captionSettings.position_x ?? 0.5,
          position_y: captionSettings.position_y ?? 0.85,
          stroke_color: captionSettings.stroke_color || '#000000',
        },
      }

      const resp = await fetch(
        `http://localhost:8000/api/sessions/${sessionId}/clips/${clipId}/render`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        },
      )

      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}))
        throw new Error(err.detail || `HTTP ${resp.status}`)
      }

      const { task_id } = await resp.json()
      if (!task_id) throw new Error('No task_id returned')
      startRender(task_id, sessionId)
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Render failed')
    }
  }

  const handleTimeUpdate = useCallback(() => {
    if (playerRef.current) {
      const t = playerRef.current.currentTime
      currentTimeRef.current = t
      // Loop: when playback hits trim end, snap back to trim start
      if (t >= endTrim && duration > 0) {
        playerRef.current.currentTime = startTrim
        currentTimeRef.current = startTrim
        setCurrentTime(startTrim)
        return
      }
      setCurrentTime(t)
    }
  }, [startTrim, endTrim, duration])

  const handleSeek = useCallback((t) => {
    if (playerRef.current) {
      playerRef.current.currentTime = t
      setCurrentTime(t)
    }
  }, [])

  const handleTrimChange = useCallback((s, e) => { setStartTrim(s); setEndTrim(e) }, [])

  const handleTrimEnd = useCallback((trimStart) => {
    if (playerRef.current) {
      playerRef.current.currentTime = trimStart
      setCurrentTime(trimStart)
    }
  }, [])

  const handlePlayToggle = useCallback(() => {
    if (!playerRef.current) return
    if (playerRef.current.paused) {
      playerRef.current.play()
    } else {
      playerRef.current.pause()
    }
  }, [])

  const handleRateChange = useCallback((rate) => {
    setPlaybackRate(rate)
    if (playerRef.current) playerRef.current.playbackRate = rate
  }, [])

  const handleStepFrame = useCallback((dir) => {
    if (!playerRef.current || !duration) return
    const step = 1 / 24
    const next = Math.max(0, Math.min(duration, currentTime + dir * step))
    playerRef.current.currentTime = next
    setCurrentTime(next)
  }, [duration, currentTime])

  // ── Active pan based on currentTime (ref'd to avoid callback churn) ──
  const activePanRef = useRef(panSegments[0])
  const activePan = useMemo(() => {
    const seg = panSegments.find(s => currentTime >= s.start && currentTime < s.end)
    const p = seg || panSegments[0]
    activePanRef.current = p
    return p
  }, [currentTime, panSegments])

  // ── Pan drag handlers — stable callbacks, read from ref ─────────
  const handlePanStart = useCallback((clientX) => {
    panDragRef.current = { startX: clientX, startPosX: activePanRef.current.posX }
  }, [])

  const handlePanMove = useCallback((clientX) => {
    const drag = panDragRef.current
    const el = containerRef.current
    if (!drag || !el) return
    const rect = el.getBoundingClientRect()
    const dx = clientX - drag.startX
    const deltaPct = (dx / rect.width) * 100
    const newPosX = Math.max(0, Math.min(100, drag.startPosX - deltaPct))
    const cur = activePanRef.current
    setPanSegments(prev =>
      prev.map(s =>
        s.start === cur.start && s.end === cur.end
          ? { ...s, posX: Math.round(newPosX * 10) / 10 }
          : s
      )
    )
  }, [])

  const handlePanEnd = useCallback(() => {
    panDragRef.current = null
  }, [])

  useEffect(() => {
    const onMove = (e) => handlePanMove(e.clientX)
    const onUp = () => handlePanEnd()
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [handlePanMove, handlePanEnd])

  // ── Render context ─────────────────────────────────────────────
  const { startRender } = useRender()

  // ── Keyboard shortcuts ─────────────────────────────────────────
  useKeyboardShortcuts({
    onPlayToggle: handlePlayToggle,
    onStepFrame: handleStepFrame,
  })

  return (
    <div className="h-screen w-full flex flex-col overflow-hidden bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif]">
      {/* ── Header — matches reference 3-column grid ── */}
      <header className="h-12 border-b border-zinc-800/60 shrink-0">
        <div className="h-full grid grid-cols-3 items-center px-4">
          {/* Left: back + title */}
          <div className="flex items-center justify-start gap-3">
            <button onClick={() => navigate(-1)} className="p-1.5 rounded-lg text-zinc-500 hover:text-white hover:bg-zinc-800 transition-all">
              <ArrowLeft size={16} />
            </button>
            <h1 className="text-sm font-semibold text-white">Video Studio</h1>
            <span className="text-[10px] text-zinc-600 hidden sm:inline">{sessionId}</span>
          </div>

          {/* Center: timer */}
          <div className="flex items-center justify-center">
            <TimerDisplay videoRef={playerRef} />
          </div>

          {/* Right: render button */}
          <div className="flex items-center justify-end gap-2">
            <button onClick={handleExport} disabled={isExporting || !videoUrl}
              className={`inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg text-xs font-semibold transition-all ${isExporting
                  ? 'bg-zinc-800 text-zinc-500 cursor-not-allowed'
                  : 'bg-indigo-600 hover:bg-indigo-500 text-white'
                }`}>
              {isExporting ? <LoaderCircle size={13} className="animate-spin" /> : <Download size={13} />}
              {isExporting ? 'Rendering...' : 'Render'}
            </button>
          </div>
        </div>
      </header>

      {/* ── Main content row: left sidebar / center / right sidebar ── */}
      <div className="flex-1 min-h-0 flex flex-row overflow-hidden">
        {/* Left — Interactive Transcript (matches reference's media-panel sidebar) */}
        <div className="hidden lg:block w-80 shrink-0 border-r border-zinc-800/60 overflow-y-auto">
          <InteractiveTranscript
            blocks={transcriptBlocks}
            currentTime={currentTime}
            onSeek={handleSeek}
            videoRef={playerRef}
            isTranscribing={isTranscribing}
            onTranscribe={handleTranscribe}
          />
        </div>

        {/* Center — video canvas + transport + timeline stacked vertically */}
        <div className="flex-1 min-w-0 flex flex-col overflow-hidden">
          {/* Video preview area — flex-1 so it grabs remaining space */}
          <div className="flex-1 min-h-0 flex items-center justify-center p-4 relative">
            {videoUrl ? (
              <div className={
                crop === '9:16'
                  ? 'relative h-full max-h-full aspect-[9/16] bg-black rounded-lg overflow-hidden shadow-2xl'
                  : 'relative w-full max-w-5xl aspect-video bg-zinc-900 rounded-lg overflow-hidden border border-zinc-800 shadow-2xl'
              }
                style={{ containerType: 'inline-size' }}>
                {videoError ? (
                  <div className="w-full h-full flex flex-col items-center justify-center gap-3">
                    <p className="text-zinc-500 text-xs">⚠️ Video not found on server</p>
                    <p className="text-zinc-700 text-[10px] font-mono max-w-[90%] truncate" title={videoUrl}>{videoUrl}</p>
                    <button onClick={() => { setVideoError(false); setVideoUrlIndex(0); }}
                      className="text-indigo-400 text-[10px] hover:text-indigo-300 transition-colors">
                      ↻ Retry
                    </button>
                  </div>
                ) : (
                  <>
                    {/* ── Video container — pan via object-position in 9:16 ── */}
                    <div
                      ref={containerRef}
                      onMouseDown={(e) => crop === '9:16' && handlePanStart(e.clientX)}
                      className={`absolute inset-0 ${crop === '9:16'
                        ? 'overflow-hidden cursor-grab active:cursor-grabbing'
                        : 'overflow-visible'
                        }`}
                    >
                      <video
                        key={videoUrl}
                        ref={playerRef}
                        src={videoUrl}
                        onError={handleVideoError}
                        onLoadedMetadata={(e) => {
                          const d = e.currentTarget.duration
                          setDuration(d)
                          setEndTrim(Math.min(endTrim, d))
                        }}
                        onTimeUpdate={handleTimeUpdate}
                        onPlay={() => setPlaying(true)}
                        onPause={() => setPlaying(false)}
                        className={
                          crop === '9:16'
                            ? 'w-full h-full object-cover transition-[object-position] duration-300 ease-out'
                            : 'w-full h-full object-contain'
                        }
                        style={
                          crop === '9:16'
                            ? { objectPosition: `${activePan.posX}% 50%` }
                            : { objectPosition: 'center' }
                        }
                      />
                    </div>
                    <CanvasOverlay
                      crop={crop}
                      hookText={hookText}
                      captionsEnabled={captionsEnabled}
                      currentTime={currentTime}
                      trimStart={startTrim}
                      transcriptBlocks={transcriptBlocks}
                      captionFont={captionStyle}
                      hookPosition={hookPosition}
                      captionStyle={resolvedCaptionStyle}
                      hookStyle={resolvedHookStyle}
                      onHookDragEnd={(pos) => setHookPosition(pos)}
                    />
                  </>
                )}
              </div>
            ) : (
              <LoaderCircle size={32} className="animate-spin text-zinc-600" />
            )}
          </div>

          {/* Transport controls */}
          <div className="shrink-0 px-6 py-2 border-t border-zinc-800/60">
            <TransportControls
              videoRef={playerRef}
              playing={playing}
              currentTime={currentTime}
              duration={duration}
              onSeek={handleSeek}
              onPlayToggle={handlePlayToggle}
              playbackRate={playbackRate}
              onRateChange={handleRateChange}
            />
          </div>

          {/* Timeline — fixed bottom section, matches reference's timeline area */}
          <div className="shrink-0 overflow-hidden">
            <VideoTimelineNoMemo
              videoUrl={videoUrl}
              videoRef={playerRef}
              duration={duration}
              startTime={startTrim}
              endTime={endTrim}
              currentTime={currentTime}
              onSeek={handleSeek}
              onTrimChange={handleTrimChange}
              onTrimEnd={handleTrimEnd}
              transcriptBlocks={transcriptBlocks}
              hookText={hookText}
            />
          </div>
        </div>

        {/* Right — Inspector (matches reference's right-panel sidebar) */}
        <div className="w-80 shrink-0 border-l border-zinc-800/60 overflow-y-auto">
          <InspectorPanel
            crop={crop} setCrop={setCrop}
            fontOverride={fontOverride} setFontOverride={setFontOverride}
            hookText={hookText} setHookText={setHookText}
            captionsEnabled={captionsEnabled} setCaptionsEnabled={setCaptionsEnabled}
            captionStyle={captionStyle} setCaptionStyle={setCaptionStyle}
            startTrim={startTrim} endTrim={endTrim}
            rendering={isExporting} error={error}
            isAutoFraming={isAutoFraming} onAutoFrame={handleAutoFrame}
            panSegments={panSegments} setPanSegments={setPanSegments}
            currentTime={currentTime} duration={duration}
            onSavePan={handleSavePan}
            onSeek={handleSeek}
            hookPosition={hookPosition}
            thumbnailMode={thumbnailMode} setThumbnailMode={setThumbnailMode}
            thumbnailTime={thumbnailTime} setThumbnailTime={setThumbnailTime}
            thumbnailImage={thumbnailImage} setThumbnailImage={setThumbnailImage}
            voiceHookType={voiceHookType} setVoiceHookType={setVoiceHookType}
            voiceHookText={voiceHookText} setVoiceHookText={setVoiceHookText}
            voiceHookAudio={voiceHookAudio} setVoiceHookAudio={setVoiceHookAudio}
            voiceHookFileName={voiceHookFileName}
            isGeneratingVoice={isGeneratingVoice} onGenerateVoice={handleGenerateVoice}
            onThumbnailTimeSave={handleThumbnailTimeSave}
            trendingAudio={trendingAudio} trendingFileName={trendingFileName}
            trendingVolume={trendingVolume} setTrendingVolume={setTrendingVolume}
            trendingDucking={trendingDucking} setTrendingDucking={setTrendingDucking}
            onTrendingUpload={handleTrendingUpload} onTrendingClear={handleTrendingClear}
            trendingUploading={trendingUploading}
          />
        </div>
      </div>

    </div>
  )
}
