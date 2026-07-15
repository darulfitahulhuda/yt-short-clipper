import { useState, useEffect, useRef, useMemo } from 'react'
import { CheckCircle, LoaderCircle, RotateCcw } from 'lucide-react'
import { Card } from './shared'

const FONTS = [
  'Inter', 'Arial', 'Arial Black', 'Helvetica',
  'Impact', 'Montserrat', 'Orbitron', 'Anton',
  'Bebas Neue', 'Russo One', 'Poppins',
  'Times New Roman', 'Courier New', 'Georgia', 'Verdana',
]
const ANIMATIONS = ['none', 'fade', 'typewriter', 'slide-up', 'highlight']
const SAMPLE_WORDS = ['KARENA', 'MUTER-MUTER', 'DISLEKTIK', 'HURUF', 'NYERANG']

// UKURAN FONT DI-UPDATE UNTUK SKALA VIDEO 1080px (Absolut)
const TEMPLATES = {
  custom: { font: 'Inter', size: 100, color: '#ffffff', bg: '#000000', bgOpacity: 0.45, anim: 'typewriter', chunk: 4, label: 'Custom' },
  mrbeast: { font: 'Impact', size: 130, color: '#ffffff', bg: '#000000', bgOpacity: 0.50, anim: 'highlight', chunk: 3, label: 'MrBeast' },
  capcut: { font: 'Montserrat', size: 120, color: '#ffffff', bg: '#1a1a2e', bgOpacity: 0.55, anim: 'fade', chunk: 4, label: 'CapCut' },
  minimal: { font: 'Inter', size: 100, color: '#ffffff', bg: '#000000', bgOpacity: 0.30, anim: 'none', chunk: 5, label: 'Minimal' },
  neon: { font: 'Orbitron', size: 110, color: '#00ffff', bg: '#0d0221', bgOpacity: 0.50, anim: 'slide-up', chunk: 3, label: 'Neon Glow' },
}

function chunkWords(words, size) {
  const result = []
  for (let i = 0; i < words.length; i += size) {
    result.push(words.slice(i, i + size))
  }
  return result
}

function CaptionPreview({ font, fontSize, color, bgColor, bgOpacity, chunkSize = 4, animation = 'typewriter', bgImage }) {
  const [chunkIdx, setChunkIdx] = useState(0)
  const timerRef = useRef(null)

  const chunks = useMemo(() => chunkWords(SAMPLE_WORDS, chunkSize), [chunkSize])

  useEffect(() => {
    setChunkIdx(prev => (prev >= chunks.length ? 0 : prev))
  }, [chunks.length])

  useEffect(() => {
    timerRef.current = setInterval(() => {
      setChunkIdx(i => (i + 1) % chunks.length)
    }, 700)
    return () => clearInterval(timerRef.current)
  }, [chunks.length])

  const activeChunk = chunks[chunkIdx] || []

  const getWordStyle = (i) => {
    const isActive = i === chunkIdx

    switch (animation) {
      case 'highlight':
        return {
          opacity: isActive ? 1 : 0.4,
          transform: isActive ? 'scale(1.1)' : 'scale(1)',
          transition: 'all 0.2s ease-in-out',
        }
      case 'typewriter':
        return {
          opacity: i <= chunkIdx ? 1 : 0,
          transition: 'all 0.2s ease-in-out',
        }
      case 'fade':
        return {
          opacity: isActive ? 1 : 0,
          transition: 'opacity 0.4s ease',
        }
      case 'slide-up':
        return {
          opacity: isActive ? 1 : 0,
          transform: isActive ? 'translateY(0)' : 'translateY(15px)',
          transition: 'all 0.3s ease-out',
        }
      case 'none':
      default:
        return { opacity: 1 }
    }
  }

  return (
    <div
      className="aspect-[9/16] w-full bg-zinc-950 border-2 border-zinc-800 rounded-2xl relative overflow-hidden shadow-2xl select-none"
      style={{ containerType: 'inline-size' }}
    >
      {/* Background image overlay (debug only, not sent to backend) */}
      {bgImage && (
        <div className="absolute inset-0 z-0">
          <img src={bgImage} alt="preview bg" className="w-full h-full object-cover" />
        </div>
      )}
      <div className="absolute inset-0 bg-gradient-to-br from-zinc-800/40 via-zinc-900/60 to-black z-[1]" />
      <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent z-[1]" />

      {/* Caption di bottom tengah */}
      <div className="absolute bottom-[15%] left-1/2 z-10 pointer-events-none" style={{ transform: 'translateX(-50%)' }}>
        <div
          className="inline-flex flex-row flex-wrap justify-center items-center gap-x-2 gap-y-1 shadow-lg"
          style={{
            fontFamily: font,
            fontSize: `${(fontSize / 1080) * 100}cqw`,
            color: color,
            backgroundColor: `rgba(${hexToRgb(bgColor)}, ${bgOpacity})`,
            textShadow: '0 2px 8px rgba(0,0,0,0.7)',
            padding: '0.15em 0.35em',
            lineHeight: 1.4,
            WebkitBoxDecorationBreak: 'clone',
            boxDecorationBreak: 'clone',
          }}
        >
          {activeChunk.map((word, i) => (
            <span key={word + i} className="leading-snug inline-block" style={getWordStyle(i)}>
              {word}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}

function hexToRgb(hex) {
  const c = hex.replace('#', '')
  return parseInt(c.substring(0, 2), 16) + ', ' +
    parseInt(c.substring(2, 4), 16) + ', ' +
    parseInt(c.substring(4, 6), 16)
}

export default function CaptionStyleSettings({ onSave, saving, initialData }) {
  const [template, setTemplate] = useState('custom')
  const [font, setFont] = useState('Inter')
  const [fontSize, setFontSize] = useState(130) // Default membesar
  const [color, setColor] = useState('#ffffff')
  const [bgColor, setBgColor] = useState('#000000')
  const [bgOpacity, setBgOpacity] = useState(0.45)
  const [animation, setAnimation] = useState('typewriter')
  const [chunkSize, setChunkSize] = useState(4)
  const [timingOffset, setTimingOffset] = useState(0.0)
  const [posX, setPosX] = useState(0.5)
  const [posY, setPosY] = useState(0.85)
  const [bgImage, setBgImage] = useState(() => {
    try { return localStorage.getItem('cs_debug_bg_image') || '' } catch { return '' }
  })
  const fileInputRef = useRef(null)

  // Auto-save debug background to localStorage (not sent to backend)
  useEffect(() => {
    try { localStorage.setItem('cs_debug_bg_image', bgImage) } catch { /* noop */ }
  }, [bgImage])

  function handleBgFile(e) {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = () => setBgImage(reader.result)
    reader.readAsDataURL(file)
  }

  function handleBgUrl(e) {
    const val = e.target.value.trim()
    setBgImage(val || '')
  }

  useEffect(() => {
    if (!initialData) return
    if (initialData.template) setTemplate(initialData.template)
    if (initialData.font) setFont(initialData.font)
    if (initialData.font_size) setFontSize(initialData.font_size)
    if (initialData.color) setColor(initialData.color)
    if (initialData.background_color) setBgColor(initialData.background_color)
    if (initialData.background_opacity !== undefined) setBgOpacity(initialData.background_opacity)
    if (initialData.animation) setAnimation(initialData.animation)
    if (initialData.chunk_size) setChunkSize(initialData.chunk_size)
    if (initialData.timing_offset !== undefined) setTimingOffset(initialData.timing_offset)
    if (initialData.position_x !== undefined) setPosX(initialData.position_x)
    if (initialData.position_y !== undefined) setPosY(initialData.position_y)
  }, [initialData])

  const handleTemplateChange = (val) => {
    setTemplate(val)
    if (val === 'custom') return
    const tpl = TEMPLATES[val]
    if (!tpl) return
    setFont(tpl.font)
    setFontSize(tpl.size)
    setColor(tpl.color)
    setBgColor(tpl.bg)
    setBgOpacity(tpl.bgOpacity)
    setAnimation(tpl.anim)
    setChunkSize(tpl.chunk)
    setPosX(0.5)
    setPosY(0.85)
  }

  const handleReset = () => {
    handleTemplateChange('mrbeast')
  }

  return (
    <div className="space-y-5">
      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-1">Caption Style</h3>
        <p className="text-xs text-zinc-500 mb-4">Configure the appearance and timing of AI-generated captions.</p>

        <div className="flex flex-col xl:flex-row gap-8 items-start">
          {/* Left: Form controls */}
          <div className="flex-1 w-full space-y-6">
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Caption Template</label>
              <select value={template} onChange={(e) => handleTemplateChange(e.target.value)}
                className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200">
                {Object.entries(TEMPLATES).map(([key, tpl]) => (
                  <option key={key} value={key}>{tpl.label}</option>
                ))}
              </select>
            </div>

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
                {/* RANGE SKALA VIDEO ABSOLUT */}
                <input type="range" min="40" max="200" value={fontSize} onChange={(e) => setFontSize(Number(e.target.value))}
                  className="w-full h-1.5 accent-indigo-500" />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Text Color</label>
              <div className="flex items-center gap-2">
                <input type="color" value={color} onChange={(e) => setColor(e.target.value)}
                  className="w-9 h-9 rounded-lg border border-zinc-700 bg-transparent cursor-pointer" />
                <span className="text-xs text-zinc-400">{color}</span>
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Background / Box Color</label>
              <div className="flex items-center gap-2 mb-2">
                <input type="color" value={bgColor} onChange={(e) => setBgColor(e.target.value)}
                  className="w-9 h-9 rounded-lg border border-zinc-700 bg-transparent cursor-pointer" />
                <span className="text-xs text-zinc-400">{bgColor}</span>
              </div>
              <div>
                <label className="block text-[10px] text-zinc-500 mb-0.5">Opacity: {Math.round(bgOpacity * 100)}%</label>
                <input type="range" min="0" max="1" step="0.05" value={bgOpacity} onChange={(e) => setBgOpacity(parseFloat(e.target.value))}
                  className="w-full h-1.5 accent-indigo-500" />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Animation</label>
              <select value={animation} onChange={(e) => setAnimation(e.target.value)}
                className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200">
                {ANIMATIONS.map((a) => <option key={a} value={a}>{a.charAt(0).toUpperCase() + a.slice(1).replace('-', ' ')}</option>)}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Words per line: {chunkSize}</label>
              <input type="range" min="1" max="8" step="1" value={chunkSize} onChange={(e) => setChunkSize(Number(e.target.value))}
                className="w-full h-1.5 accent-indigo-500" />
              <div className="flex justify-between text-[9px] text-zinc-600 mt-0.5 px-0.5">
                <span>1</span><span>2</span><span>3</span><span>4</span><span>5</span><span>6</span><span>7</span><span>8</span>
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Timing Offset: {timingOffset.toFixed(1)}s</label>
              <input type="range" min="-1.0" max="1.0" step="0.1" value={timingOffset} onChange={(e) => setTimingOffset(parseFloat(e.target.value))}
                className="w-full h-1.5 accent-indigo-500" />
            </div>
          </div>

          {/* Right: Live Preview */}
          <div className="w-full max-w-[320px] shrink-0 mx-auto xl:mx-0">
            <label className="block text-[10px] font-semibold text-zinc-500 uppercase tracking-wider mb-2">Live Preview</label>
            {/* Debug background image (localStorage, not sent to backend) */}
            <div className="mb-2 space-y-1.5">
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  placeholder="Paste image URL (debug only)…"
                  value={bgImage?.startsWith('data:') ? '' : (bgImage || '')}
                  onChange={handleBgUrl}
                  className="flex-1 h-7 px-2 rounded-md bg-zinc-800 border border-zinc-700 text-[10px] text-zinc-300 placeholder:text-zinc-600"
                />
                <span className="text-[9px] text-zinc-600">or</span>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="shrink-0 px-2 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 text-[10px] text-zinc-300"
                >📁 File</button>
                {bgImage && (
                  <button
                    type="button"
                    onClick={() => setBgImage('')}
                    className="shrink-0 px-1.5 py-1 rounded-md bg-zinc-800 hover:bg-red-800 border border-zinc-700 text-[10px] text-zinc-400"
                  >✕</button>
                )}
              </div>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                className="hidden"
                onChange={handleBgFile}
              />
            </div>
            <CaptionPreview font={font} fontSize={fontSize} color={color} bgColor={bgColor} bgOpacity={bgOpacity} chunkSize={chunkSize} animation={animation} bgImage={bgImage} />
          </div>
        </div>
      </Card>

      <div className="flex gap-3">
        <button type="button" onClick={handleReset}
          className="flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs font-semibold transition-all">
          <RotateCcw size={13} /> Reset to Default
        </button>
        <button type="button"
          onClick={() => onSave({
            template,
            font, font_size: fontSize, color,
            background_color: bgColor, background_opacity: bgOpacity,
            animation, chunk_size: chunkSize, timing_offset: timingOffset,
            position_x: posX, position_y: posY,
          })}
          disabled={saving}
          className="flex-1 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2">
          {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
          {saving ? 'Saving...' : 'Save Caption Style Settings'}
        </button>
      </div>
    </div>
  )
}