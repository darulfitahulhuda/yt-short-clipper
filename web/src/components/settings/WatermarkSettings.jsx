import { useState, useEffect, useRef } from 'react'
import { Image, CheckCircle, LoaderCircle, FolderOpen } from 'lucide-react'
import { Card, Toggle, SliderInput } from './shared'

export default function WatermarkSettings({ onSave, saving, initialData }) {
  const [enabled, setEnabled] = useState(false)
  const [watermarkPath, setWatermarkPath] = useState('')
  const [opacity, setOpacity] = useState(80)
  const [size, setSize] = useState(15)
  const [posX, setPosX] = useState(0.85)
  const [posY, setPosY] = useState(0.05)
  const previewRef = useRef(null)
  const dragging = useRef(false)
  const fileInputRef = useRef(null)

  useEffect(() => {
    if (!initialData) return
    if (initialData.enabled !== undefined) setEnabled(initialData.enabled)
    if (initialData.image_path) setWatermarkPath(initialData.image_path)
    if (initialData.opacity !== undefined) setOpacity(Math.round(initialData.opacity * 100))
    if (initialData.scale !== undefined) setSize(Math.round(initialData.scale * 100))
    if (initialData.position_x !== undefined) setPosX(initialData.position_x)
    if (initialData.position_y !== undefined) setPosY(initialData.position_y)
  }, [initialData])

  function handleFileSelected(e) {
    const file = e.target.files?.[0]
    if (file) setWatermarkPath(file.name)
    e.target.value = ''
  }

  function handleMouseDown(e) {
    dragging.current = true
    handleMouseMove(e)
  }

  function handleMouseMove(e) {
    if (!dragging.current || !previewRef.current) return
    const rect = previewRef.current.getBoundingClientRect()
    const x = (e.clientX - rect.left) / rect.width
    const y = (e.clientY - rect.top) / rect.height
    setPosX(Math.max(0, Math.min(1, x)))
    setPosY(Math.max(0, Math.min(1, y)))
  }

  function handleMouseUp() { dragging.current = false }

  useEffect(() => {
    document.addEventListener('mousemove', handleMouseMove)
    document.addEventListener('mouseup', handleMouseUp)
    return () => { document.removeEventListener('mousemove', handleMouseMove); document.removeEventListener('mouseup', handleMouseUp) }
  }, [])

  return (
    <div className="space-y-5">
      <Card>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-bold text-zinc-200">Enable Watermark</h3>
          <Toggle checked={enabled} onChange={() => setEnabled(!enabled)} />
        </div>
        <div className={`space-y-5 ${enabled ? '' : 'opacity-40 pointer-events-none'}`}>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Watermark Image</label>
            <div className="flex gap-2">
              <input type="text" value={watermarkPath} onChange={(e) => setWatermarkPath(e.target.value)} placeholder="Select PNG image..."
                className="flex-1 h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent" />
              <input ref={fileInputRef} type="file" accept="image/png,image/jpeg,image/jpg" className="hidden" onChange={handleFileSelected} />
              <button type="button" onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 px-4 h-9 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs font-medium transition-colors"><FolderOpen size={14} /> Browse</button>
            </div>
          </div>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-2">Position (drag to adjust)</label>
            <div className="flex justify-center">
              <div ref={previewRef}
                className="w-[180px] h-[320px] bg-black rounded-lg border border-zinc-700 relative overflow-hidden select-none"
                onMouseDown={(e) => { if (enabled) handleMouseDown(e) }}>
                <div className="absolute inset-0 flex items-center justify-center pointer-events-none"><p className="text-xs text-zinc-600">9:16 Preview</p></div>
                {enabled && (
                  <div className="absolute w-10 h-6 rounded border border-white/50 flex items-center justify-center pointer-events-none transition-shadow duration-75 hover:shadow-lg"
                    style={{ left: `${posX * 100}%`, top: `${posY * 100}%`, transform: 'translate(-50%, -50%)', background: `rgba(255,255,255,${opacity / 200})` }}>
                    <Image size={12} className="text-white/80" />
                  </div>
                )}
              </div>
            </div>
            <div className="flex gap-4 justify-center mt-2 text-[10px] text-zinc-500">
              <span>X: {Math.round(posX * 100)}%</span>
              <span>Y: {Math.round(posY * 100)}%</span>
            </div>
          </div>
          <SliderInput label="Opacity" value={opacity} onChange={setOpacity} min={0} max={100} step={1} suffix="%" />
          <SliderInput label="Size" value={size} onChange={setSize} min={5} max={50} step={1} suffix="%" />
        </div>
      </Card>
      <button type="button" onClick={() => onSave({ enabled, image_path: watermarkPath, position_x: posX, position_y: posY, opacity: opacity / 100, scale: size / 100 })} disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Watermark Settings'}
      </button>
    </div>
  )
}
