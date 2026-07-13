import { useState, useEffect, useRef } from 'react'
import { CheckCircle, LoaderCircle } from 'lucide-react'
import { Card } from './shared'

function hexToRgb(hex) {
  const c = hex.replace('#', '')
  return parseInt(c.substring(0, 2), 16) + ', ' +
         parseInt(c.substring(2, 4), 16) + ', ' +
         parseInt(c.substring(4, 6), 16)
}

export default function CreditWatermarkSettings({ onSave, saving, initialData }) {
  const [enabled, setEnabled] = useState(true)
  const [channelName, setChannelName] = useState('')
  const [posX, setPosX] = useState(0.5)
  const [posY, setPosY] = useState(0.95)
  const [sizePct, setSizePct] = useState(3)    // 2-8%
  const [opacity, setOpacity] = useState(70)    // 10-100%

  useEffect(() => {
    if (!initialData) return
    if (initialData.enabled !== undefined) setEnabled(initialData.enabled)
    if (initialData.channel_name) setChannelName(initialData.channel_name)
    if (initialData.position_x !== undefined) setPosX(initialData.position_x)
    if (initialData.position_y !== undefined) setPosY(initialData.position_y)
    // Desktop stores size as 0.03 (3%). Frontend stores as 3 (int).
    if (initialData.size !== undefined) setSizePct(Math.round(initialData.size * 100))
    if (initialData.opacity !== undefined) setOpacity(Math.round(initialData.opacity * 100))
  }, [initialData])

  const previewText = channelName
    ? `Source: ${channelName}`
    : 'Source: This is Channel Name'

  // Preview canvas simulation
  const previewRef = useRef(null)

  return (
    <div className="space-y-5">
      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-1">Credit Watermark</h3>
        <p className="text-xs text-zinc-500 mb-4">
          Automatically adds channel name as credit text on generated clips
        </p>

        {/* Enable toggle */}
        <label className="flex items-center gap-2 text-sm text-zinc-300 mb-5 cursor-pointer">
          <input type="checkbox" checked={enabled} onChange={() => setEnabled(!enabled)}
            className="accent-indigo-500 w-4 h-4" />
          <span className="font-semibold">Enable Credit Watermark</span>
        </label>

        <div className={`space-y-6 ${enabled ? '' : 'opacity-30 pointer-events-none'}`}>
          {/* Channel name */}
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Channel Name</label>
            <input type="text" value={channelName} onChange={(e) => setChannelName(e.target.value)}
              placeholder="@yourchannel"
              className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
          </div>

          {/* ── 2-column: controls + preview ── */}
          <div className="flex flex-col xl:flex-row gap-8 items-start">
            {/* Left: sliders */}
            <div className="flex-1 w-full space-y-5">
              {/* Position X */}
              <div>
                <label className="block text-xs font-bold text-zinc-300 mb-1">X Position: {Math.round(posX * 100)}%</label>
                <input type="range" min="0" max="1" step="0.01" value={posX}
                  onChange={(e) => setPosX(parseFloat(e.target.value))}
                  className="w-full h-1.5 accent-indigo-500" />
              </div>
              <div>
                <label className="block text-xs font-bold text-zinc-300 mb-1">Y Position: {Math.round(posY * 100)}%</label>
                <input type="range" min="0" max="1" step="0.01" value={posY}
                  onChange={(e) => setPosY(parseFloat(e.target.value))}
                  className="w-full h-1.5 accent-indigo-500" />
              </div>

              {/* Size (% of video height) — match desktop 2-8% */}
              <div>
                <label className="block text-xs font-bold text-zinc-300 mb-1">Text Size: {sizePct}%</label>
                <input type="range" min="2" max="8" step="1" value={sizePct}
                  onChange={(e) => setSizePct(Number(e.target.value))}
                  className="w-full h-1.5 accent-indigo-500" />
                <div className="flex justify-between text-[9px] text-zinc-600 mt-0.5 px-0.5">
                  <span>2%</span><span>3%</span><span>4%</span><span>5%</span><span>6%</span><span>7%</span><span>8%</span>
                </div>
              </div>

              {/* Opacity */}
              <div>
                <label className="block text-xs font-bold text-zinc-300 mb-1">Opacity: {opacity}%</label>
                <input type="range" min="10" max="100" step="5" value={opacity}
                  onChange={(e) => setOpacity(Number(e.target.value))}
                  className="w-full h-1.5 accent-indigo-500" />
              </div>
            </div>

            {/* Right: live preview */}
            <div className="w-full max-w-[280px] shrink-0 mx-auto xl:mx-0">
              <label className="block text-[10px] font-semibold text-zinc-500 uppercase tracking-wider mb-2">Live Preview</label>
              <div
                ref={previewRef}
                className="aspect-[9/16] w-full bg-zinc-950 border-2 border-zinc-800 rounded-2xl relative overflow-hidden shadow-2xl cursor-crosshair select-none"
                onClick={(e) => {
                  const rect = e.currentTarget.getBoundingClientRect()
                  setPosX((e.clientX - rect.left) / rect.width)
                  setPosY((e.clientY - rect.top) / rect.height)
                }}
              >
                {/* Video background */}
                <div className="absolute inset-0 bg-gradient-to-br from-zinc-800/40 via-zinc-900/60 to-black" />
                <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent" />

                {/* Guideline grid */}
                <div className="absolute inset-0 pointer-events-none">
                  <div className="absolute top-1/3 left-0 right-0 h-px bg-white/5" />
                  <div className="absolute top-2/3 left-0 right-0 h-px bg-white/5" />
                  <div className="absolute left-1/3 top-0 bottom-0 w-px bg-white/5" />
                  <div className="absolute left-2/3 top-0 bottom-0 w-px bg-white/5" />
                </div>

                {/* Credit text — draggable via click */}
                <div
                  className="absolute z-10 pointer-events-none"
                  style={{
                    left: `${posX * 100}%`,
                    top: `${posY * 100}%`,
                    transform: 'translate(-50%, -50%)',
                  }}
                >
                  <span
                    className="inline-block px-4 py-2 rounded-lg shadow-lg text-center"
                    style={{
                      fontFamily: 'Inter, system-ui, sans-serif',
                      fontSize: `${Math.max(10, Math.min(28, 480 * sizePct / 100 * 0.25))}px`,
                      color: `rgba(255, 255, 255, ${opacity / 100})`,
                      backgroundColor: `rgba(0, 0, 0, ${opacity / 100 * 0.5})`,
                    }}
                  >
                    {previewText}
                  </span>
                </div>

                {/* Position dot */}
                <div
                  className="absolute z-10 w-2.5 h-2.5 bg-indigo-400 rounded-full shadow-lg shadow-indigo-500/50 pointer-events-none"
                  style={{
                    left: `${posX * 100}%`,
                    top: `${posY * 100}%`,
                    transform: 'translate(-50%, -50%)',
                  }}
                />
              </div>
              <p className="text-[9px] text-zinc-600 mt-1 text-center">Click anywhere to reposition</p>
            </div>
          </div>
        </div>
      </Card>

      <button onClick={() => onSave({
        enabled,
        channel_name: channelName,
        position_x: posX,
        position_y: posY,
        size: sizePct / 100,   // send as decimal like desktop
        opacity: opacity / 100,
      })} disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Credit Watermark Settings'}
      </button>
    </div>
  )
}
