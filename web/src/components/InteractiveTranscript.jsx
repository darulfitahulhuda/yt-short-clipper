import { useRef, useEffect, memo } from 'react'

// ── Types (JSDoc for reference) ──────────────────────────────────
/**
 * @typedef {Object} WordSegment
 * @property {number}  start   — start time (seconds)
 * @property {number}  end     — end time (seconds)
 * @property {string}  text    — word or phrase
 * @property {string}  [speaker] — speaker label
 *
 * @typedef {Object} TranscriptBlock
 * @property {number}  start
 * @property {number}  end
 * @property {string}  text
 * @property {string}  [speaker]
 * @property {WordSegment[]} [words]
 */

/**
 * Interactive transcript — word-highlighted, click-to-seek+play, auto-scroll.
 *
 * Props:
 *   blocks         — TranscriptBlock[]
 *   currentTime    — video's currentTime (seconds)
 *   onSeek         — (time: number) => void — seek video to time
 *   videoRef       — React.RefObject<HTMLVideoElement> — to auto-play on click
 *   isTranscribing — boolean — show loading state on Generate button
 *   onTranscribe   — () => void — call backend Whisper endpoint
 */
export default function InteractiveTranscript({
  blocks = [],
  currentTime = 0,
  onSeek,
  videoRef,
  isTranscribing = false,
  onTranscribe,
}) {
  const scrollRef = useRef(null)
  const prevActiveIdx = useRef(-1)

  // ── Find active word/block indices (pure computation, no state) ──
  let activeWordIdx = -1
  let activeBlockIdx = -1

  outer:
  for (let b = 0; b < blocks.length; b++) {
    const block = blocks[b]
    const words = block.words?.length
      ? block.words
      : [{ start: block.start, end: block.end, text: block.text }]

    for (let w = 0; w < words.length; w++) {
      if (currentTime >= words[w].start && currentTime < words[w].end) {
        activeWordIdx = w
        activeBlockIdx = b
        break outer
      }
    }
  }

  // ── Auto-scroll to active word ──────────────────────────────────
  useEffect(() => {
    if (activeWordIdx < 0 || activeBlockIdx < 0) return
    if (activeWordIdx === prevActiveIdx.current) return
    prevActiveIdx.current = activeWordIdx

    const el = scrollRef.current?.querySelector(
      `[data-word-idx="${activeWordIdx}"][data-block-idx="${activeBlockIdx}"]`
    )
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [activeWordIdx, activeBlockIdx])

  // ── Word click: seek then play ──────────────────────────────────
  const handleWordClick = (start) => {
    if (!videoRef?.current) return
    onSeek?.(start)
    if (videoRef.current.paused) {
      videoRef.current.play()
    }
  }

  // ── Empty state: show Generate button ────────────────────────────
  if (!blocks.length) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-zinc-600 text-xs p-6">
        <p className="mb-1">No transcript</p>
        <p className="text-[10px] mb-4">Generate with AI Whisper</p>
        <button
          disabled={isTranscribing}
          onClick={onTranscribe}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:bg-zinc-800 disabled:text-zinc-600 text-white text-xs font-semibold transition-all"
        >
          {isTranscribing ? (
            <>Transcribing…</>
          ) : (
            <>Generate Transcript</>
          )}
        </button>
      </div>
    )
  }

  return (
    <aside className="h-full flex flex-col bg-zinc-950/80 overflow-hidden select-none">
      {/* ── Header ── */}
      <div className="flex items-center gap-2 px-4 py-3 border-b border-zinc-800/60 shrink-0">
        <span className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">
          Transcript
        </span>
        <span className="text-[10px] text-zinc-700">{blocks.length} seg</span>
        <div className="ml-auto">
          <button
            disabled={isTranscribing}
            onClick={onTranscribe}
            className="text-[9px] font-medium text-indigo-400 hover:text-indigo-300 disabled:text-zinc-700 transition-colors"
          >
            {isTranscribing ? '…' : 'Regenerate AI'}
          </button>
        </div>
      </div>

      {/* ── Scrollable word list ── */}
      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto px-4 py-3 space-y-3 scrollbar-thin scrollbar-thumb-zinc-800 scrollbar-track-transparent"
      >
        {blocks.map((block, bIdx) => {
          const isActiveBlock = bIdx === activeBlockIdx
          const words = block.words?.length
            ? block.words
            : [{ start: block.start, end: block.end, text: block.text }]

          return (
            <div
              key={`block-${bIdx}`}
              className={`leading-relaxed transition-opacity duration-200 ${
                isActiveBlock ? 'opacity-100' : 'opacity-40 hover:opacity-70'
              }`}
            >
              {/* Speaker label */}
              {block.speaker && (
                <span className="text-[11px] font-medium text-indigo-400 block mb-0.5">
                  {block.speaker}
                </span>
              )}

              {/* Word row */}
              <p className="text-sm leading-7">
                {words.map((word, wIdx) => {
                  const isActive = bIdx === activeBlockIdx && wIdx === activeWordIdx
                  return (
                    <span
                      key={wIdx}
                      data-word-idx={wIdx}
                      data-block-idx={bIdx}
                      onClick={() => handleWordClick(word.start)}
                      className={`cursor-pointer rounded-sm px-0.5 transition-all duration-100 ${
                        isActive
                          ? 'bg-amber-400/20 text-amber-300 font-semibold shadow-[0_0_0_1px_rgba(251,191,36,0.3)]'
                          : 'text-zinc-300 hover:text-white hover:bg-zinc-800'
                      }`}
                    >
                      {word.text}
                      {' '}
                    </span>
                  )
                })}
              </p>

              {/* Time label */}
              <span className="text-[9px] font-mono text-zinc-700 mt-0.5 block">
                {fmt(block.start)} — {fmt(block.end)}
              </span>
            </div>
          )
        })}
      </div>
    </aside>
  )
}

// ── Memo-export — prevents parent re-render when scrubbing ────────
export const MemoTranscript = memo(InteractiveTranscript)

// ── Format seconds → MM:SS.mm ────────────────────────────────────
function fmt(s) {
  if (!s || isNaN(s)) return '00:00.00'
  const m = Math.floor(s / 60)
  const sec = (s % 60).toFixed(2)
  return `${String(m).padStart(2, '0')}:${sec.padStart(5, '0')}`
}
