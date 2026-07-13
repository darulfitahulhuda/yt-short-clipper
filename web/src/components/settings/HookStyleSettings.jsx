import { useState, useEffect, useRef, useCallback } from 'react'
import { CheckCircle, LoaderCircle } from 'lucide-react'
import { Card } from './shared'

const FONTS = [
  'Inter', 'Arial', 'Arial Black', 'Helvetica',
  'Impact', 'Montserrat', 'Orbitron', 'Anton',
  'Bebas Neue', 'Russo One', 'Poppins',
  'Times New Roman', 'Courier New', 'Georgia', 'Verdana',
]
const ANIMATIONS = ['none', 'fade', 'slide-up', 'slide-left', 'bounce', 'typewriter']


// HOOK TEMPLATES — scaled to 1080px reference (same as caption)
const HOOK_TEMPLATES = {
  custom: { label: 'Custom' },
  opus_yellow: { font: 'Impact', size: 120, color: '#ffff00', bgEnabled: false, strokeEnabled: true, strokeColor: '#000000', label: 'Opus Yellow' },
  clean_dark: { font: 'Inter', size: 90, color: '#ffffff', bgEnabled: true, bgColor: '#000000', bgOpacity: 0.6, strokeEnabled: false, label: 'Clean Dark' },
  neon_cyan: { font: 'Orbitron', size: 100, color: '#00ffff', bgEnabled: false, strokeEnabled: true, strokeColor: '#000000', label: 'Neon Cyan' },
  tiktok_sticker: { font: 'Inter', size: 100, color: '#ffffff', bgEnabled: true, bgColor: '#111111', bgOpacity: 1, strokeEnabled: false, label: 'TikTok Sticker' },
  hormozi_box: { font: 'Montserrat', size: 110, color: '#FDE047', bgEnabled: true, bgColor: '#000000', bgOpacity: 0.95, strokeEnabled: false, label: 'Hormozi Box' },
  supreme_red: { font: 'Arial Black', size: 100, color: '#ffffff', bgEnabled: true, bgColor: '#DC2626', bgOpacity: 1, strokeEnabled: false, label: 'Supreme Red' },
  beast_energy: { font: 'Impact', size: 130, color: '#ffffff', bgEnabled: false, strokeEnabled: true, strokeColor: '#000000', label: 'Beast Energy' },
  cinematic: { font: 'Georgia', size: 85, color: '#f3f4f6', bgEnabled: false, strokeEnabled: true, strokeColor: '#1f2937', label: 'Cinematic Quote' },
  hacker_terminal: { font: 'Courier New', size: 90, color: '#4ade80', bgEnabled: true, bgColor: '#000000', bgOpacity: 0.85, strokeEnabled: false, label: 'Hacker Terminal' },
}

// ── Custom Draggable + Resizable (no react-rnd) ──
function HookPreview({
  font, fontSize, fontColor,
  bgEnabled, bgColor, bgOpacity,
  strokeEnabled, strokeColor,
  posX, posY, template,
  previewBg, previewText,
  onPositionChange, onSizeChange,
}) {
  const boxRef = useRef(null)
  const previewRef = useRef(null)
  const [localPos, setLocalPos] = useState({ x: 0, y: 0 })
  const [active, setActive] = useState(false)
  const dragRef = useRef({ x: 0, y: 0, ox: 0, oy: 0 })

  const isTikTok = template === 'tiktok_sticker'

  // Init position from percentage to px
  useEffect(() => {
    const el = previewRef.current
    if (!el) return
    setLocalPos({
      x: Math.round(posX * el.offsetWidth),
      y: Math.round(posY * el.offsetHeight),
    })
  }, [posX, posY])

  // ── bg / stroke style helpers ──
  const bgStyle = bgEnabled ? {
    backgroundColor: `rgba(${parseInt(bgColor.slice(1, 3), 16)}, ${parseInt(bgColor.slice(3, 5), 16)}, ${parseInt(bgColor.slice(5, 7), 16)}, ${bgOpacity})`,
    padding: '0.2em 0.4em',
    lineHeight: 1.4,
    WebkitBoxDecorationBreak: 'clone',
    boxDecorationBreak: 'clone',
  } : {}

  const strokeStyle = strokeEnabled ? {
    textShadow: `${strokeColor} 0px 0px 6px, ${strokeColor} 0px 0px 12px, rgba(0,0,0,0.6) 0px 4px 8px`,
  } : {}

  // ── Drag handlers (use refs to avoid stale closure) ──
  const onMouseDown = useCallback((e) => {
    if (e.button !== 0) return
    e.preventDefault()
    setActive(true)
    dragRef.current = {
      x: e.clientX,
      y: e.clientY,
      ox: localPos.x,
      oy: localPos.y,
    }

    const onMove = (ev) => {
      const dx = ev.clientX - dragRef.current.x
      const dy = ev.clientY - dragRef.current.y
      const parent = previewRef.current
      if (!parent) return
      const newX = Math.max(0, Math.min(parent.offsetWidth, dragRef.current.ox + dx))
      const newY = Math.max(0, Math.min(parent.offsetHeight, dragRef.current.oy + dy))
      setLocalPos({ x: newX, y: newY })
    }

    const onUp = () => {
      setActive(false)
      document.removeEventListener('mousemove', onMove)
      document.removeEventListener('mouseup', onUp)
      const parent = previewRef.current
      const rect = boxRef.current
      if (parent && rect && onPositionChange) {
        onPositionChange(
          Math.min(1, Math.max(0, rect.offsetLeft / parent.offsetWidth)),
          Math.min(1, Math.max(0, rect.offsetTop / parent.offsetHeight))
        )
      }
    }

    document.addEventListener('mousemove', onMove)
    document.addEventListener('mouseup', onUp)
  }, [localPos, onPositionChange])

  // ── Resize handles (corner drag) ──
  const onCornerDown = useCallback((e, corner) => {
    e.stopPropagation()
    e.preventDefault()
    setActive(true)
    const startX = e.clientX
    const startY = e.clientY
    const origW = boxRef.current?.offsetWidth || 80

    const onMove = (ev) => {
      const dx = ev.clientX - startX
      const dy = ev.clientY - startY
      let scale = 1
      if (corner.includes('right')) scale = Math.max(0.3, (origW + dx) / origW)
      if (corner.includes('left')) scale = Math.max(0.3, (origW - dx) / origW)
      if (corner.includes('bottom') && !corner.includes('left') && !corner.includes('right')) scale = Math.max(0.3, (origW + dy) / origW)
      if (corner.includes('top')) scale = Math.max(0.3, (origW - dy) / origW)
      scale = Math.min(3, scale)
      if (onSizeChange) {
        onSizeChange(Math.round(Math.min(200, Math.max(40, (fontSize || 120) * scale))))
      }
    }

    const onUp = () => {
      setActive(false)
      document.removeEventListener('mousemove', onMove)
      document.removeEventListener('mouseup', onUp)
    }

    document.addEventListener('mousemove', onMove)
    document.addEventListener('mouseup', onUp)
  }, [fontSize, onSizeChange])

  const cornerHandle = (corner) => (
    <div
      key={corner}
      className="absolute w-2.5 h-2.5 bg-white border border-cyan-400 rounded-sm shadow-sm z-30"
      style={{
        [corner.includes('top') ? 'top' : 'bottom']: -5,
        [corner.includes('left') ? 'left' : 'right']: -5,
        cursor: `${corner}-resize`,
      }}
      onMouseDown={(e) => onCornerDown(e, corner)}
    />
  )

  const corners = ['top-left', 'top-right', 'bottom-left', 'bottom-right']

  return (
    <div ref={previewRef} className="relative w-full aspect-[9/16] bg-zinc-900 rounded-xl overflow-hidden border border-zinc-700" style={{ containerType: 'inline-size' }}>
      {/* Custom or default background */}
      {previewBg ? (
        <img src={previewBg} alt="Custom bg" className="absolute inset-0 w-full h-full object-cover z-0 pointer-events-none" />
      ) : (
        <div className="absolute inset-0 bg-gradient-to-br from-zinc-800/40 via-zinc-900/60 to-black z-0 pointer-events-none" />
      )}
      {/* Bottom gradient for text readability */}
      <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent z-0 pointer-events-none" />

      {/* Rule-of-thirds grid */}
      <div className="absolute inset-0 pointer-events-none">
        <div className="absolute top-1/3 left-0 right-0 h-px bg-white/5" />
        <div className="absolute top-2/3 left-0 right-0 h-px bg-white/5" />
        <div className="absolute left-1/3 top-0 bottom-0 w-px bg-white/5" />
        <div className="absolute left-2/3 top-0 bottom-0 w-px bg-white/5" />
      </div>

      {/* Draggable hook text */}
      <div
        ref={boxRef}
        className="absolute z-10 select-none"
        style={{
          left: localPos.x,
          top: localPos.y,
          transform: 'translate(-50%, -50%)',
          width: 'max-content',
          maxWidth: '90%',
          cursor: active ? 'grabbing' : 'grab',
        }}
        onMouseDown={onMouseDown}
        onMouseEnter={() => setActive(true)}
        onMouseLeave={() => {
          // Only deactivate if not currently dragging
        }}
      >
        <div
          className={`flex items-center justify-center text-center leading-tight break-words whitespace-normal transition-shadow ${active ? 'ring-2 ring-cyan-400' : 'ring-1 ring-transparent hover:ring-1 hover:ring-cyan-400/50'
            }`}
          style={{
            fontFamily: font,
            fontSize: `${(fontSize / 1080) * 100}cqw`,
            color: fontColor,
            ...strokeStyle,
            ...bgStyle,
            boxShadow: isTikTok ? '-4px 4px 0px #00ffff, 4px -4px 0px #ff004f' : undefined,
          }}
        >
          {previewText}
        </div>

        {/* Corner handles — visible on hover/active */}
        {(active) && corners.map(cornerHandle)}
      </div>

      {/* Bottom-left watermark */}
      <div className="absolute bottom-2 left-2 text-[9px] text-zinc-600/50 font-mono select-none">
        {fontSize}px · {font}
      </div>
    </div>
  )
}

export default function HookStyleSettings({ onSave, saving, initialData }) {
  const [template, setTemplate] = useState('custom')
  const [font, setFont] = useState('Inter')
  const [fontSize, setFontSize] = useState(120)
  const [fontColor, setFontColor] = useState('#ffffff')
  const [posX, setPosX] = useState(0.5)
  const [posY, setPosY] = useState(0.15)
  const [animation, setAnimation] = useState('fade')
  const [bgEnabled, setBgEnabled] = useState(true)
  const [bgColor, setBgColor] = useState('#000000')
  const [bgOpacity, setBgOpacity] = useState(0.55)
  const [strokeEnabled, setStrokeEnabled] = useState(false)
  const [strokeColor, setStrokeColor] = useState('#000000')
  const [ttsSpeed, setTtsSpeed] = useState(1.0)
  const [previewBg, setPreviewBg] = useState(null)
  const [previewText, setPreviewText] = useState("Om curhat kalau dia disleksia dan parahnya takut penyakit itu turun ke anaknya.")

  const handleBgUpload = (e) => {
    const file = e.target.files[0]
    if (file) setPreviewBg(URL.createObjectURL(file))
  }

  useEffect(() => {
    if (!initialData) return
    if (initialData.template) setTemplate(initialData.template)
    if (initialData.font) setFont(initialData.font)
    if (initialData.font_size) setFontSize(initialData.font_size)
    if (initialData.font_color) setFontColor(initialData.font_color)
    if (initialData.position_x !== undefined) setPosX(initialData.position_x)
    if (initialData.position_y !== undefined) setPosY(initialData.position_y)
    if (initialData.animation) setAnimation(initialData.animation)
    if (initialData.bg_enabled !== undefined) setBgEnabled(initialData.bg_enabled)
    if (initialData.bg_color) setBgColor(initialData.bg_color)
    if (initialData.bg_opacity !== undefined) setBgOpacity(initialData.bg_opacity)
    if (initialData.stroke_enabled !== undefined) setStrokeEnabled(initialData.stroke_enabled)
    if (initialData.stroke_color) setStrokeColor(initialData.stroke_color)
    if (initialData.tts_speed !== undefined) setTtsSpeed(initialData.tts_speed)
  }, [initialData])

  function handleTemplateChange(val) {
    setTemplate(val)
    if (val === 'custom') return
    const tpl = HOOK_TEMPLATES[val]
    if (!tpl) return
    setFont(tpl.font)
    setFontSize(tpl.size)
    setFontColor(tpl.color)
    setBgEnabled(tpl.bgEnabled)
    if (tpl.bgColor !== undefined) setBgColor(tpl.bgColor)
    if (tpl.bgOpacity !== undefined) setBgOpacity(tpl.bgOpacity)
    setStrokeEnabled(tpl.strokeEnabled)
    if (tpl.strokeColor !== undefined) setStrokeColor(tpl.strokeColor)
  }

  return (
    <div className="space-y-5">
      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-1">Hook Text Style</h3>
        <p className="text-xs text-zinc-500 mb-4">Customize the appearance of hook overlays on your clips. Drag the text in the preview to position it; drag the corners to resize.</p>

        <div className="flex flex-col xl:flex-row gap-8 items-start">
          {/* Left: Form controls */}
          <div className="flex-1 w-full space-y-6">
            {/* Template */}
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Hook Template</label>
              <select value={template} onChange={(e) => handleTemplateChange(e.target.value)}
                className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200">
                {Object.entries(HOOK_TEMPLATES).map(([key, tpl]) => (
                  <option key={key} value={key}>{tpl.label}</option>
                ))}
              </select>
            </div>

            {/* Preview text */}
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Sample Text (Preview Only)</label>
              <textarea
                value={previewText}
                onChange={(e) => setPreviewText(e.target.value)}
                rows={2}
                className="w-full px-3 py-2 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 resize-none focus:outline-none focus:ring-1 focus:ring-indigo-500 transition-colors"
                placeholder="Type something to test..."
              />
            </div>

            {/* Font */}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-bold text-zinc-300 mb-1">Font Family</label>
                <select value={font} onChange={(e) => setFont(e.target.value)}
                  className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200">
                  {FONTS.map((f) => <option key={f} value={f}>{f}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-bold text-zinc-300 mb-1">Font Size: {fontSize}</label>
                <input type="range" min="40" max="200" value={fontSize} onChange={(e) => setFontSize(Number(e.target.value))}
                  className="w-full h-1.5 accent-indigo-500" />
              </div>
            </div>

            {/* Font Color */}
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Font Color</label>
              <div className="flex items-center gap-2">
                <input type="color" value={fontColor} onChange={(e) => setFontColor(e.target.value)}
                  className="w-9 h-9 rounded-lg border border-zinc-700 bg-transparent cursor-pointer" />
                <span className="text-xs text-zinc-400">{fontColor}</span>
              </div>
            </div>

            {/* Background box */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-xs font-bold text-zinc-300">Background Box</label>
                <button
                  type="button"
                  onClick={() => setBgEnabled(!bgEnabled)}
                  className={`relative w-9 h-5 rounded-full transition-colors ${bgEnabled ? 'bg-indigo-600' : 'bg-zinc-700'}`}
                >
                  <span className={`absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white transition-transform ${bgEnabled ? 'translate-x-4' : ''}`} />
                </button>
              </div>
              {bgEnabled && (
                <div className="space-y-2 pl-2 border-l-2 border-zinc-700">
                  <div className="flex items-center gap-2">
                    <input type="color" value={bgColor} onChange={(e) => setBgColor(e.target.value)}
                      className="w-9 h-9 rounded-lg border border-zinc-700 bg-transparent cursor-pointer" />
                    <span className="text-xs text-zinc-400">{bgColor}</span>
                  </div>
                  <div>
                    <label className="block text-[10px] text-zinc-500 mb-0.5">Background Opacity: {Math.round(bgOpacity * 100)}%</label>
                    <input type="range" min="0" max="1" step="0.05" value={bgOpacity} onChange={(e) => setBgOpacity(parseFloat(e.target.value))}
                      className="w-full h-1.5 accent-indigo-500" />
                  </div>
                </div>
              )}
            </div>

            {/* Stroke */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-xs font-bold text-zinc-300">Text Stroke / Outline</label>
                <button
                  type="button"
                  onClick={() => setStrokeEnabled(!strokeEnabled)}
                  className={`relative w-9 h-5 rounded-full transition-colors ${strokeEnabled ? 'bg-indigo-600' : 'bg-zinc-700'}`}
                >
                  <span className={`absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white transition-transform ${strokeEnabled ? 'translate-x-4' : ''}`} />
                </button>
              </div>
              {strokeEnabled && (
                <div className="flex items-center gap-2 pl-2 border-l-2 border-zinc-700">
                  <input type="color" value={strokeColor} onChange={(e) => setStrokeColor(e.target.value)}
                    className="w-9 h-9 rounded-lg border border-zinc-700 bg-transparent cursor-pointer" />
                  <span className="text-xs text-zinc-400">{strokeColor}</span>
                </div>
              )}
            </div>

            {/* Animation */}
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Animation</label>
              <select value={animation} onChange={(e) => setAnimation(e.target.value)}
                className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200">
                {ANIMATIONS.map((a) => <option key={a} value={a}>{a.replace('-', ' ').replace(/\b\w/g, (c) => c.toUpperCase())}</option>)}
              </select>
            </div>

            {/* TTS Speed */}
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">TTS Speed: {ttsSpeed.toFixed(1)}x</label>
              <input type="range" min="0.25" max="4.0" step="0.25" value={ttsSpeed} onChange={(e) => setTtsSpeed(parseFloat(e.target.value))}
                className="w-full h-1.5 accent-indigo-500" />
              <div className="flex justify-between text-[9px] text-zinc-600 mt-0.5 px-0.5">
                <span>0.25x</span><span>1x</span><span>2x</span><span>4x</span>
              </div>
            </div>

            {/* XY fine-tune sliders */}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-bold text-zinc-300 mb-1">X: {(posX * 100).toFixed(0)}%</label>
                <input type="range" min="0" max="1" step="0.01" value={posX} onChange={(e) => setPosX(parseFloat(e.target.value))}
                  className="w-full h-1.5 accent-indigo-500" />
              </div>
              <div>
                <label className="block text-xs font-bold text-zinc-300 mb-1">Y: {(posY * 100).toFixed(0)}%</label>
                <input type="range" min="0" max="1" step="0.01" value={posY} onChange={(e) => setPosY(parseFloat(e.target.value))}
                  className="w-full h-1.5 accent-indigo-500" />
              </div>
            </div>
          </div>

          {/* Right: Live Preview */}
          <div className="w-full max-w-[320px] shrink-0 mx-auto xl:mx-0">
            <div className="flex items-center justify-between mb-2">
              <label className="block text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Live Preview</label>
              <label className="cursor-pointer text-[10px] font-semibold text-indigo-400 hover:text-indigo-300 transition-colors">
                + Set Background
                <input type="file" accept="image/*" className="hidden" onChange={handleBgUpload} />
              </label>
            </div>
            <HookPreview
              font={font} fontSize={fontSize}
              fontColor={fontColor}
              bgEnabled={bgEnabled} bgColor={bgColor} bgOpacity={bgOpacity}
              strokeEnabled={strokeEnabled} strokeColor={strokeColor}
              posX={posX} posY={posY}
              template={template}
              previewBg={previewBg} previewText={previewText}
              onPositionChange={(x, y) => { setPosX(x); setPosY(y) }}
              onSizeChange={(v) => setFontSize(v)}
            />
          </div>
        </div>
      </Card>

      <button type="button"
        onClick={() => onSave({
          template,
          font, font_size: fontSize, font_color: fontColor,
          bg_enabled: bgEnabled, bg_color: bgColor, bg_opacity: bgOpacity,
          stroke_enabled: strokeEnabled, stroke_color: strokeColor,
          position_x: posX, position_y: posY,
          animation, tts_speed: ttsSpeed,
        })}
        disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Hook Style Settings'}
      </button>
    </div>
  )
}
