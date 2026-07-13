import { useState, useEffect } from 'react'
import { CheckCircle, LoaderCircle } from 'lucide-react'
import { Card, SliderInput } from './shared'

export default function KeywordZoomSettings({ onSave, saving, initialData }) {
  const [enabled, setEnabled] = useState(false)
  const [zoomAmount, setZoomAmount] = useState(0.3)

  useEffect(() => {
    if (!initialData) return
    if (initialData.enabled !== undefined) setEnabled(initialData.enabled)
    if (initialData.zoom_amount !== undefined) setZoomAmount(initialData.zoom_amount)
  }, [initialData])

  return (
    <div className="space-y-5">
      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-3">Keyword Auto-Zoom</h3>
        <label className="flex items-center gap-2 text-xs text-zinc-300 mb-4 cursor-pointer">
          <input type="checkbox" checked={enabled} onChange={() => setEnabled(!enabled)} className="accent-indigo-500" />
          Zoom in on emphasis words
        </label>
        <div className={`space-y-4 ${enabled ? '' : 'opacity-40 pointer-events-none'}`}>
          <SliderInput label="Zoom Intensity" value={zoomAmount * 100} onChange={(v) => setZoomAmount(v / 100)} min={10} max={60} step={1} suffix="%" />
        </div>
      </Card>
      <button onClick={() => onSave({ enabled, zoom_amount: zoomAmount })} disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Keyword Zoom Settings'}
      </button>
    </div>
  )
}
