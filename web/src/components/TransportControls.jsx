import { useRef, useEffect, useCallback, memo } from 'react'
import { Play, Pause, ChevronLeft, ChevronRight } from 'lucide-react'

const SPEEDS = [0.5, 1, 1.5, 2]

function formatTime(s) {
  if (!s || isNaN(s)) return '00:00.00'
  const m = Math.floor(s / 60)
  const sec = (s % 60).toFixed(2)
  return `${String(m).padStart(2, '0')}:${sec.padStart(5, '0')}`
}

/**
 * Custom transport controls replacing native <video controls>.
 *
 * Props:
 *   videoRef      — <video> element ref
 *   playing       — boolean (is video playing)
 *   currentTime   — seconds
 *   duration      — seconds
 *   onSeek        — (t: number) => void
 *   onPlayToggle  — () => void
 *   playbackRate  — number
 *   onRateChange  — (rate: number) => void
 */
const TransportControls = memo(function TransportControls({
  videoRef,
  playing,
  currentTime,
  duration,
  onSeek,
  onPlayToggle,
  playbackRate,
  onRateChange,
}) {
  const seekRef = useRef(null)
  const dragRef = useRef(null)

  const pct = duration > 0 ? (currentTime / duration) * 100 : 0

  // ── Seek via click on bar ────────────────────────────────────────
  const handleSeekClick = useCallback((e) => {
    const rect = seekRef.current?.getBoundingClientRect()
    if (!rect || !duration) return
    const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
    onSeek(ratio * duration)
  }, [duration, onSeek])

  // ── Drag playhead ────────────────────────────────────────────────
  const handleMouseDown = useCallback((e) => {
    e.preventDefault()
    const rect = seekRef.current?.getBoundingClientRect()
    if (!rect || !duration) return
    const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
    onSeek(ratio * duration)
    dragRef.current = true
  }, [duration, onSeek])

  useEffect(() => {
    function onMove(e) {
      if (!dragRef.current) return
      const rect = seekRef.current?.getBoundingClientRect()
      if (!rect || !duration) return
      const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
      onSeek(ratio * duration)
    }
    function onUp() { dragRef.current = false }
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [duration, onSeek])

  // ── Frame step ──────────────────────────────────────────────────
  const stepFrame = useCallback((dir) => {
    if (!videoRef?.current || !duration) return
    const step = 1 / 24 // ≈ 1 frame at 24fps
    const next = Math.max(0, Math.min(duration, currentTime + dir * step))
    onSeek(next)
  }, [videoRef, duration, currentTime, onSeek])

  // ── Speed cycle ──────────────────────────────────────────────────
  const cycleSpeed = useCallback(() => {
    const idx = SPEEDS.indexOf(playbackRate)
    const next = SPEEDS[(idx + 1) % SPEEDS.length]
    onRateChange(next)
    if (videoRef?.current) videoRef.current.playbackRate = next
  }, [playbackRate, onRateChange, videoRef])

  const disabled = !duration || duration <= 0

  return (
    <div className="flex items-center gap-3 px-4 py-2.5 bg-zinc-900/90 border border-zinc-800/60 rounded-lg backdrop-blur-sm">
      {/* Play/Pause */}
      <button
        disabled={disabled}
        onClick={onPlayToggle}
        className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-all disabled:opacity-30 disabled:cursor-not-allowed"
        title={playing ? 'Pause (Space)' : 'Play (Space)'}
      >
        {playing ? <Pause size={14} fill="currentColor" /> : <Play size={14} fill="currentColor" />}
      </button>

      {/* Frame step back */}
      <button
        disabled={disabled}
        onClick={() => stepFrame(-1)}
        className="p-1 rounded-lg text-zinc-500 hover:text-white hover:bg-zinc-800 transition-all disabled:opacity-30 disabled:cursor-not-allowed"
        title="Frame back (←)"
      >
        <ChevronLeft size={13} />
      </button>

      {/* Frame step forward */}
      <button
        disabled={disabled}
        onClick={() => stepFrame(1)}
        className="p-1 rounded-lg text-zinc-500 hover:text-white hover:bg-zinc-800 transition-all disabled:opacity-30 disabled:cursor-not-allowed"
        title="Frame forward (→)"
      >
        <ChevronRight size={13} />
      </button>

      {/* Time display */}
      <span className="text-[11px] font-mono text-zinc-400 tabular-nums min-w-[80px]">
        {formatTime(currentTime)} / {formatTime(duration)}
      </span>

      {/* Seek bar */}
      <div
        ref={seekRef}
        className="flex-1 h-5 flex items-center cursor-pointer group relative"
        onClick={handleSeekClick}
        onMouseDown={handleMouseDown}
      >
        {/* Track bg */}
        <div className="w-full h-1 rounded-full bg-zinc-700 group-hover:h-1.5 transition-all" />

        {/* Progress fill */}
        <div
          className="absolute left-0 h-1 rounded-full bg-indigo-500 group-hover:h-1.5 transition-all pointer-events-none"
          style={{ width: `${pct}%` }}
        />

        {/* Playhead knob */}
        <div
          className="absolute w-3 h-3 -ml-1.5 rounded-full bg-indigo-400 shadow-lg opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none"
          style={{ left: `${pct}%` }}
        />
      </div>

      {/* Speed toggle */}
      <button
        disabled={disabled}
        onClick={cycleSpeed}
        className="px-2.5 py-1 rounded-md text-[10px] font-mono font-semibold text-zinc-400 bg-zinc-800 hover:bg-zinc-700 hover:text-white transition-all disabled:opacity-30 disabled:cursor-not-allowed"
        title="Toggle playback speed"
      >
        {playbackRate}×
      </button>
    </div>
  )
})

export default TransportControls
