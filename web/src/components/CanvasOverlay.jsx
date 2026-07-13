import { memo, useMemo, useRef, useCallback } from 'react'

/**
 * Live preview overlay — CQW-scaled hook text + captions matching Settings page.
 * Relies on parent container having `style={{ containerType: 'inline-size' }}` so cqw resolves.
 *
 * Props:
 *   crop              — '9:16' | '16:9'
 *   hookText          — string
 *   captionsEnabled   — boolean
 *   currentTime       — video playback position (seconds)
 *   trimStart         — trim start boundary
 *   transcriptBlocks  — [{ start, end, text }]
 *   captionFont       — style key (legacy)
 *   hookPosition      — { x, y } 0-100 %
 *   captionStyle      — full object from settings (font, font_size, color, background_color, background_opacity, position_x, position_y)
 *   hookStyle         — full object from settings (font, font_size, font_color, bg_enabled, bg_color, bg_opacity, stroke_enabled, stroke_color, position_x, position_y)
 *   onHookDragEnd     — (pos) => void
 */

function hexToRgb(hex) {
  const c = (hex || '#000000').replace('#', '')
  return parseInt(c.substring(0, 2), 16) + ', ' +
    parseInt(c.substring(2, 4), 16) + ', ' +
    parseInt(c.substring(4, 6), 16)
}

const CanvasOverlay = memo(function CanvasOverlay({
  crop,
  hookText,
  captionsEnabled,
  currentTime = 0,
  trimStart = 0,
  transcriptBlocks = [],
  captionFont = 'mrbeast',
  hookPosition = { x: 50, y: 15 },
  captionStyle = {},
  hookStyle = {},
  onHookDragEnd,
}) {
  const isPortrait = crop === '9:16'
  const dragRef = useRef(null)
  const overlayRef = useRef(null)

  // ── Derive resolved values with defaults (same formula as CaptionPreview) ──
  const resolvedCaption = useMemo(() => ({
    font: captionStyle.font || 'Impact',
    fontSize: captionStyle.font_size || 130,
    color: captionStyle.color || '#ffffff',
    bgColor: captionStyle.background_color || '#000000',
    bgOpacity: captionStyle.background_opacity ?? 0.45,
  }), [captionStyle])

  const resolvedHook = useMemo(() => ({
    font: hookStyle.font || 'Impact',
    fontSize: hookStyle.font_size || 90,
    fontColor: hookStyle.font_color || '#ffffff',
    bgEnabled: hookStyle.bg_enabled ?? true,
    bgColor: hookStyle.bg_color || '#000000',
    bgOpacity: hookStyle.bg_opacity ?? 0.6,
    strokeEnabled: hookStyle.stroke_enabled ?? false,
    strokeColor: hookStyle.stroke_color || '#000000',
  }), [hookStyle])

  // ── Active caption text ──────────────────────────────────────────
  const activeCaption = useMemo(() => {
    if (!captionsEnabled || !transcriptBlocks.length) return ''
    for (const block of transcriptBlocks) {
      if (currentTime >= block.start && currentTime < block.end) {
        return block.text
      }
    }
    return ''
  }, [currentTime, transcriptBlocks, captionsEnabled])

  // ── Hook visibility: first 5s within trim window ─────────────────
  const showHook = hookText && currentTime >= trimStart && currentTime < trimStart + 5

  // ── Stroke shadow (same as HookPreview) ──────────────────────────
  const strokeShadow = resolvedHook.strokeEnabled
    ? `${resolvedHook.strokeColor} 0px 0px 6px, ${resolvedHook.strokeColor} 0px 0px 12px, rgba(0,0,0,0.6) 0px 4px 8px`
    : '0 2px 8px rgba(0,0,0,0.6)'

  // ── Drag handlers — pointer events on hook element ──────────────
  const handlePointerDown = useCallback((e) => {
    e.stopPropagation()
    e.currentTarget.setPointerCapture(e.pointerId)
    const rect = overlayRef.current?.getBoundingClientRect()
    if (!rect) return
    dragRef.current = {
      startX: e.clientX,
      startY: e.clientY,
      originX: hookPosition.x,
      originY: hookPosition.y,
      rect,
    }
  }, [hookPosition.x, hookPosition.y])

  const handlePointerMove = useCallback((e) => {
    if (!dragRef.current) return
    const { startX, startY, originX, originY, rect } = dragRef.current
    const dx = e.clientX - startX
    const dy = e.clientY - startY
    const x = Math.max(0, Math.min(100, (dx / rect.width) * 100 + originX))
    const y = Math.max(0, Math.min(100, (dy / rect.height) * 100 + originY))
    const el = e.currentTarget
    el.style.left = `${x}%`
    el.style.top = `${y}%`
    el.__dragPos = { x, y }
  }, [])

  const handlePointerUp = useCallback((e) => {
    if (!dragRef.current) return
    const pos = e.currentTarget.__dragPos || hookPosition
    dragRef.current = null
    onHookDragEnd?.(pos)
  }, [hookPosition, onHookDragEnd])

  return (
    <div ref={overlayRef} className="absolute inset-0 pointer-events-none z-10 overflow-hidden rounded-lg">
      {/* ── Crop mask / letterbox ──────────────────────────────── */}
      {!isPortrait && (
        <svg className="w-full h-full" viewBox="0 0 100 100" preserveAspectRatio="none">
          <polygon points="0,0 100,0 100,10 0,10" fill="rgba(0,0,0,0.65)" />
          <polygon points="0,90 100,90 100,100 0,100" fill="rgba(0,0,0,0.65)" />
        </svg>
      )}

      {/* ── Guideline grid ────────────────────────────────────── */}
      <div className="absolute inset-0" aria-hidden>
        <div className="absolute top-1/3 left-0 right-0 h-px bg-white/5" />
        <div className="absolute top-2/3 left-0 right-0 h-px bg-white/5" />
        <div className="absolute left-1/3 top-0 bottom-0 w-px bg-white/5" />
        <div className="absolute left-2/3 top-0 bottom-0 w-px bg-white/5" />
      </div>

      {/* ── Hook text — CQW-scaled, matching HookPreview ──────── */}
      {showHook && (
        <div
          className="absolute pointer-events-auto cursor-grab active:cursor-grabbing select-none z-20"
          style={{
            left: `${hookPosition.x}%`,
            top: `${hookPosition.y}%`,
            transform: 'translate(-50%, -50%)',
            transition: dragRef.current ? 'none' : 'left 0.15s ease-out, top 0.15s ease-out',
          }}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
        >
          <span
            className="text-center break-words whitespace-normal"
            style={{
              fontFamily: `'${resolvedHook.font}', 'Impact', sans-serif`,
              fontSize: `${(resolvedHook.fontSize / 1080) * 100}cqw`,
              color: resolvedHook.fontColor,
              textShadow: strokeShadow,
              lineHeight: 1.4,
              ...(resolvedHook.bgEnabled ? {
                backgroundColor: `rgba(${hexToRgb(resolvedHook.bgColor)}, ${resolvedHook.bgOpacity})`,
                padding: '0.2em 0.4em',
                WebkitBoxDecorationBreak: 'clone',
                boxDecorationBreak: 'clone',
              } : {}),
            }}
          >
            {hookText}
          </span>
        </div>
      )}

      {/* ── Live caption — CQW-scaled, matching CaptionPreview ── */}
      {captionsEnabled && activeCaption && (
        <div
          className="absolute left-1/2 z-20 pointer-events-none"
          style={{
            bottom: `${(1 - (resolvedCaption.position_y ?? 0.85)) * 100}%`,
            transform: 'translateX(-50%)',
          }}
        >
          <span
            className="justify-center items-center"
            style={{
              fontFamily: `'${resolvedCaption.font}', 'Impact', sans-serif`,
              fontSize: `${(resolvedCaption.fontSize / 1080) * 100}cqw`,
              color: resolvedCaption.color,
              backgroundColor: `rgba(${hexToRgb(resolvedCaption.bgColor)}, ${resolvedCaption.bgOpacity})`,
              textShadow: '0 2px 8px rgba(0,0,0,0.7)',
              padding: '0.15em 0.35em',
              lineHeight: 1.4,
              WebkitBoxDecorationBreak: 'clone',
              boxDecorationBreak: 'clone',
            }}
          >
            {activeCaption}
          </span>
        </div>
      )}
    </div>
  )
})

export default CanvasOverlay
