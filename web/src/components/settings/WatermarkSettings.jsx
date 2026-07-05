import { useState, useEffect } from 'react'
import { Image, CheckCircle, LoaderCircle } from 'lucide-react'
import { Card, Toggle, SliderInput } from './shared'

export default function WatermarkSettings({ onSave, saving, initialData }) {
  const [enabled, setEnabled] = useState(false)
  const [watermarkPath, setWatermarkPath] = useState('')
  const [opacity, setOpacity] = useState(80)
  const [size, setSize] = useState(15)

  useEffect(() => {
    if (!initialData) return
    if (initialData.enabled !== undefined) setEnabled(initialData.enabled)
    if (initialData.image_path) setWatermarkPath(initialData.image_path)
    if (initialData.opacity !== undefined) setOpacity(Math.round(initialData.opacity * 100))
    if (initialData.scale !== undefined) setSize(Math.round(initialData.scale * 100))
  }, [initialData])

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
              <button type="button" className="px-4 h-9 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs font-medium transition-colors">Browse</button>
            </div>
          </div>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-2">Position</label>
            <p className="text-xs text-zinc-500 mb-3">Drag the watermark to position it on the video</p>
            <div className="flex justify-center">
              <div className="w-[180px] h-[320px] bg-black rounded-lg border border-zinc-700 relative overflow-hidden">
                <div className="absolute inset-0 flex items-center justify-center"><p className="text-xs text-zinc-600">9:16 Video Preview</p></div>
                {enabled && <div className="absolute top-1 right-1 w-10 h-6 bg-white/20 rounded border border-white/30 cursor-move flex items-center justify-center" title="Watermark preview"><Image size={12} className="text-white/60" /></div>}
              </div>
            </div>
          </div>
          <SliderInput label="Opacity" value={opacity} onChange={setOpacity} min={0} max={100} step={1} suffix="%" />
          <SliderInput label="Size" value={size} onChange={setSize} min={5} max={50} step={1} suffix="%" />
        </div>
      </Card>

      <button type="button" onClick={() => onSave({
        enabled,
        image_path: watermarkPath,
        position_x: 0.85,
        position_y: 0.05,
        opacity: opacity / 100,
        scale: size / 100,
      })} disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold transition-colors flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Watermark Settings'}
      </button>
    </div>
  )
}
