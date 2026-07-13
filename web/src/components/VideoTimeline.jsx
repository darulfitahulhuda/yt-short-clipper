import { useEffect, useRef, useState, useCallback } from 'react'
import TimelineTrack from './TimelineTrack'
import useVideoThumbnails from '../hooks/useVideoThumbnails'

function formatTime(s) {
  if (!s || isNaN(s)) return '00:00.00'
  const m = Math.floor(s / 60)
  const sec = (s % 60).toFixed(2)
  return `${String(m).padStart(2, '0')}:${sec.padStart(5, '0')}`
}

/**
 * Multi-track timeline — matching react-video-editor UI shell.
 * Preserves existing trim handles, wavesurfer waveform, caption tracks.
 *
 * Props:
 *   videoUrl         – URL passed to wavesurfer
 *   videoRef         – HTML <video> element ref
 *   duration         – total duration (seconds)
 *   startTime        – trim start bound
 *   endTime          – trim end bound
 *   currentTime      – playback position (seconds)
 *   onSeek           – (t: number) => void
 *   onTrimChange     – (start, end) => void
 *   onTrimEnd        – (trimStart: number) => void
 *   transcriptBlocks – optional array of { start, end, text, speaker }
 *   hookText         – hook text for separate text track preview
 */
export default function VideoTimeline({
  videoUrl,
  videoRef,
  duration,
  startTime,
  endTime,
  currentTime = 0,
  onSeek,
  onTrimChange,
  onTrimEnd,
  transcriptBlocks = [],
  hookText = '',
}) {
  // ── Zoom state ────────────────────────────────────────────────────
  const [minPxPerSec, setMinPxPerSec] = useState(50)

  // ── Track visibility ──────────────────────────────────────────────
  const [showThumbnails, setShowThumbnails] = useState(true)
  const [showWaveform, setShowWaveform] = useState(true)
  const [showCaptions, setShowCaptions] = useState(true)
  const [showTextTrack, setShowTextTrack] = useState(true)

  // ── Refs ───────────────────────────────────────────────────────────
  const containerRef = useRef(null)
  const waveformRef = useRef(null)
  const wsRef = useRef(null)
  const dragRef = useRef(null)
  const timelineRef = useRef(null)

  // ── Thumbnails ────────────────────────────────────────────────────
  const thumbnails = useVideoThumbnails(videoUrl, duration, 30)

  // ── Computed width ─────────────────────────────────────────────────
  const contentWidth = Math.max(duration * minPxPerSec, 600)

  // ── Init wavesurfer ────────────────────────────────────────────────
  useEffect(() => {
    let ws
    async function init() {
      const WaveSurfer = (await import('wavesurfer.js')).default
      ws = WaveSurfer.create({
        container: waveformRef.current,
        waveColor: 'rgba(99,102,241,0.35)',
        progressColor: 'rgba(99,102,241,0.7)',
        cursorColor: 'transparent',
        barWidth: 2,
        barRadius: 2,
        height: 78,
        normalize: true,
        backend: 'MediaElement',
        media: videoRef?.current,
        minPxPerSec,
      })
      wsRef.current = ws
    }
    init()
    return () => { ws?.destroy() }
  }, [videoUrl])

  useEffect(() => {
    wsRef.current?.zoom(minPxPerSec)
  }, [minPxPerSec])

  // ── Pixel utils ────────────────────────────────────────────────────
  const secToPct = useCallback((sec) => {
    if (!duration) return 0
    return (sec / duration) * 100
  }, [duration])

  const pctToSec = useCallback((pct) => {
    return (pct / 100) * duration
  }, [duration])

  const playheadPct = secToPct(currentTime)

  // ── Trim handle drag ───────────────────────────────────────────────
  const latestTrimStartRef = useRef(startTime)

  const handleMouseDown = useCallback((e, handle) => {
    e.preventDefault()
    dragRef.current = { handle, startX: e.clientX, initL: startTime, initR: endTime }
  }, [startTime, endTime])

  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    function onMove(e) {
      const d = dragRef.current
      if (!d) return
      const delta = (e.clientX - d.startX) / el.scrollWidth * duration
      let L = d.initL
      let R = d.initR
      if (d.handle === 'L') {
        L = Math.max(0, Math.min(d.initL + delta, R - 1))
      } else {
        R = Math.min(duration, Math.max(d.initR + delta, L + 1))
      }
      latestTrimStartRef.current = L
      onTrimChange(L, R)
    }
    function onUp() {
      if (dragRef.current) onTrimEnd?.(latestTrimStartRef.current)
      dragRef.current = null
    }
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [duration, onTrimChange, onTrimEnd])

  // ── Click-to-seek ──────────────────────────────────────────────────
  const handleTimelineClick = useCallback((e) => {
    if (e.target !== e.currentTarget && !e.target.closest('[data-timeline-bg]')) return
    const rect = timelineRef.current?.getBoundingClientRect()
    if (!rect || !duration) return
    const ratio = (e.clientX - rect.left) / rect.width
    onSeek?.(Math.max(0, Math.min(duration, ratio * duration)))
  }, [duration, onSeek])

  // ── Draggable playhead ────────────────────────────────────────────
  const playheadDragRef = useRef(null)
  const handlePlayheadMouseDown = useCallback((e) => {
    e.preventDefault(); e.stopPropagation()
    playheadDragRef.current = true
  }, [])

  useEffect(() => {
    function onMove(e) {
      if (!playheadDragRef.current) return
      const rect = timelineRef.current?.getBoundingClientRect()
      if (!rect || !duration) return
      const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
      onSeek?.(ratio * duration)
    }
    function onUp() { playheadDragRef.current = false }
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [duration, onSeek])

  // ── Caption / hook click ──────────────────────────────────────────
  const handleSegmentClick = useCallback((start) => { onSeek?.(start) }, [onSeek])

  // ── Zoom handlers ─────────────────────────────────────────────────
  const zoomIn = useCallback(() => setMinPxPerSec(p => Math.min(200, p + 10)), [])
  const zoomOut = useCallback(() => setMinPxPerSec(p => Math.max(20, p - 10)), [])

  // ── Time ruler ticks ──────────────────────────────────────────────
  const tickInterval = minPxPerSec >= 100 ? 1 : minPxPerSec >= 50 ? 2 : 5
  const ticks = []
  for (let t = 0; t <= Math.ceil(duration); t += tickInterval) ticks.push(t)

  const L = secToPct(startTime)
  const R = secToPct(endTime)

  return (
    <div
      ref={timelineRef}
      id="timeline-container"
      data-timeline-bg
      className="flex flex-col w-full border border-zinc-800/40 rounded-lg overflow-hidden bg-zinc-950/40 select-none"
      onClick={handleTimelineClick}
    >
      {/* ── Header — reference style: 3-col grid ── */}
      <div id="timeline-header" className="h-[50px] shrink-0 flex items-center px-3 border-b border-zinc-800/40 bg-zinc-900/60">
        <div className="flex-1 flex items-center gap-1">
          {[
            { key: 'vid', label: 'V', visible: showThumbnails, set: setShowThumbnails },
            { key: 'aud', label: 'A', visible: showWaveform, set: setShowWaveform },
            { key: 'cap', label: 'C', visible: showCaptions, set: setShowCaptions },
            { key: 'txt', label: 'T', visible: showTextTrack, set: setShowTextTrack },
          ].map(t => (
            <button key={t.key} onClick={() => t.set(v => !v)}
              className={`px-1.5 py-0.5 rounded text-[9px] font-mono font-bold transition-all ${
                t.visible ? 'bg-indigo-600/20 text-indigo-400' : 'bg-zinc-800 text-zinc-600'
              }`}>
              {t.label}
            </button>
          ))}
        </div>

        {/* Center: current time / duration */}
        <div className="flex items-center gap-2 text-xs font-mono">
          <span className="text-foreground font-medium">{formatTime(currentTime)}</span>
          <span className="text-zinc-600">|</span>
          <span className="text-zinc-500">{formatTime(duration)}</span>
        </div>

        {/* Right: zoom controls */}
        <div className="flex-1 flex items-center justify-end gap-1.5">
          <button onClick={zoomOut} disabled={minPxPerSec <= 20}
            className="px-1.5 py-0.5 rounded text-[10px] text-zinc-500 hover:text-white hover:bg-zinc-800 transition-all disabled:opacity-30">−</button>
          <span className="text-[9px] font-mono text-zinc-600 min-w-[28px] text-center">{minPxPerSec}px/s</span>
          <button onClick={zoomIn} disabled={minPxPerSec >= 200}
            className="px-1.5 py-0.5 rounded text-[10px] text-zinc-500 hover:text-white hover:bg-zinc-800 transition-all disabled:opacity-30">+</button>
        </div>
      </div>

      {/* ── Ruler ── */}
      <div className="relative h-5 bg-zinc-900/60 border-b border-zinc-800/40 overflow-hidden shrink-0" ref={containerRef}>
        <div style={{ width: `${contentWidth}px`, position: 'relative', height: '100%' }}>
          {ticks.map(t => {
            const pct = secToPct(t)
            const isMajor = t % (tickInterval * 5) === 0
            return (
              <div key={t} className="absolute top-0" style={{ left: `${pct}%` }}>
                <div className={`h-full ${isMajor ? 'w-px bg-zinc-700/60' : 'w-px bg-zinc-800/40'}`} />
                {isMajor && (
                  <span className="absolute top-1 left-1 text-[8px] font-mono text-zinc-600 whitespace-nowrap">
                    {formatTime(t)}
                  </span>
                )}
              </div>
            )
          })}
        </div>
        <PlayheadTriangle pct={playheadPct} />
      </div>

      {/* ── Tracks area — matches reference flex-1 min-h-0 ── */}
      <div className="flex flex-col min-h-0 relative" data-timeline-bg>
        {/* Hook text track */}
        {showTextTrack && hookText && (
          <TimelineTrack label="Text" height={28} visible>
            <div className="absolute inset-0" style={{ minWidth: `${contentWidth}px` }}>
              <div
                className="absolute h-4 top-1/2 -translate-y-1/2 rounded-sm bg-amber-400/20 border border-amber-400/30 flex items-center px-2"
                style={{ left: `${secToPct(0)}%`, width: `${secToPct(Math.min(5, duration))}%` }}
              >
                <span className="text-[8px] text-amber-400/80 truncate font-medium">{hookText}</span>
              </div>
            </div>
          </TimelineTrack>
        )}

        {/* Video thumbnails track */}
        {showThumbnails && (
          <TimelineTrack label="Video" height={60} visible>
            <ThumbnailsStrip thumbnails={thumbnails} duration={duration} contentWidth={contentWidth} />
          </TimelineTrack>
        )}

        {/* Audio waveform track */}
        {showWaveform && (
          <TimelineTrack label="Audio" height={80} visible>
            <div ref={waveformRef} className="absolute inset-0" style={{ minWidth: `${contentWidth}px` }} />
          </TimelineTrack>
        )}

        {/* Caption segments track */}
        {showCaptions && transcriptBlocks.length > 0 && (
          <TimelineTrack label="Captions" height={32} visible>
            <div className="absolute inset-0 flex items-center px-0" style={{ minWidth: `${contentWidth}px` }}>
              {transcriptBlocks.map((block, i) => {
                const left = secToPct(block.start)
                const width = secToPct(block.end - block.start)
                const isActive = currentTime >= block.start && currentTime < block.end
                return (
                  <div key={i}
                    onClick={(e) => { e.stopPropagation(); handleSegmentClick(block.start) }}
                    className={`absolute h-5 rounded-sm cursor-pointer transition-all hover:opacity-80 ${
                      isActive ? 'bg-indigo-500/50 ring-1 ring-indigo-400' : 'bg-indigo-500/25'
                    }`}
                    style={{ left: `${left}%`, width: `${Math.max(width, 0.3)}%` }}
                    title={block.text}
                  />
                )
              })}
            </div>
          </TimelineTrack>
        )}

        {/* ── Trim overlays (span all tracks) ── */}
        <div className="absolute inset-0 pointer-events-none z-10">
          <div className="absolute top-0 bottom-0 left-0 bg-zinc-900/50" style={{ width: `${L}%` }} />
          <div className="absolute top-0 bottom-0 right-0 bg-zinc-900/50" style={{ width: `${100 - R}%` }} />
          <div className="absolute top-0 bottom-0 z-20 w-3 -ml-1.5 cursor-ew-resize flex items-center justify-center group pointer-events-auto"
            style={{ left: `${L}%` }} onMouseDown={(e) => handleMouseDown(e, 'L')}>
            <div className="w-1 h-full bg-indigo-400 rounded-full group-hover:bg-indigo-300 transition-colors" />
          </div>
          <div className="absolute top-0 bottom-0 z-20 w-3 -ml-1.5 cursor-ew-resize flex items-center justify-center group pointer-events-auto"
            style={{ left: `${R}%` }} onMouseDown={(e) => handleMouseDown(e, 'R')}>
            <div className="w-1 h-full bg-indigo-400 rounded-full group-hover:bg-indigo-300 transition-colors" />
          </div>
        </div>

        {/* ── Playhead line ── */}
        <div className="absolute top-0 bottom-0 z-20 pointer-events-none" style={{ left: `${playheadPct}%` }}>
          <div className="w-px h-full bg-indigo-400/80" />
        </div>
        <div className="absolute z-30 w-3 h-3 -ml-1.5 -translate-y-1/2 cursor-grab active:cursor-grabbing"
          style={{ left: `${playheadPct}%`, top: '0' }} onMouseDown={handlePlayheadMouseDown}>
          <div className="w-3 h-3 bg-indigo-400 rotate-45 shadow-lg shadow-indigo-500/30" />
        </div>
      </div>

      {/* ── Bottom status bar ── */}
      <div className="flex items-center justify-between px-3 py-1.5 border-t border-zinc-800/40 bg-zinc-900/60 shrink-0">
        <span className="text-[10px] font-mono text-zinc-600">{formatTime(currentTime)}</span>
        <span className="text-[10px] font-mono text-zinc-600">{formatTime(startTime)} — {formatTime(endTime)} ({(endTime - startTime).toFixed(1)}s)</span>
      </div>
    </div>
  )
}

// ── Thumbnails strip ─────────────────────────────────────────────────
function ThumbnailsStrip({ thumbnails, duration, contentWidth }) {
  if (!thumbnails) return null
  if (!thumbnails.length) {
    return <div className="flex items-center justify-center h-full text-[9px] text-zinc-700">No frames</div>
  }
  return (
    <div className="flex h-full" style={{ minWidth: `${contentWidth}px` }}>
      {thumbnails.map((frame, i) => (
        <img key={i} src={frame.dataUrl} alt="" className="h-full object-cover opacity-60"
          style={{ width: `${100 / thumbnails.length}%` }} draggable={false} />
      ))}
    </div>
  )
}

// ── Playhead triangle ────────────────────────────────────────────────
function PlayheadTriangle({ pct }) {
  return (
    <div className="absolute top-0 z-20 pointer-events-none" style={{ left: `${pct}%` }}>
      <svg width="9" height="9" viewBox="0 0 9 9" className="-ml-1">
        <polygon points="4.5,9 0,0 9,0" fill="#818cf8" />
      </svg>
    </div>
  )
}
