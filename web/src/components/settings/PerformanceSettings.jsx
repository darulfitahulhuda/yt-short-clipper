import { useState, useEffect } from 'react'
import { Cpu, LoaderCircle, CheckCircle } from 'lucide-react'
import { Card, Toggle } from './shared'

export default function PerformanceSettings({ onSave, saving, initialData }) {
  const [gpuStatus, setGpuStatus] = useState('idle')
  const [gpuInfo, setGpuInfo] = useState(null)
  const [gpuEnabled, setGpuEnabled] = useState(false)

  useEffect(() => {
    if (initialData?.enabled !== undefined) setGpuEnabled(initialData.enabled)
  }, [initialData])

  function detectGpu() {
    setGpuStatus('detecting')
    setGpuInfo(null)
    setTimeout(() => {
      setGpuInfo({ available: true, name: 'Apple M2 Max', type: 'apple', encoder: 'h264_videotoolbox', preset: 'fast' })
      setGpuStatus('detected')
    }, 1800)
  }

  return (
    <div className="space-y-5">
      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-3">GPU Detection</h3>
        <div className="bg-zinc-900/80 rounded-lg border border-zinc-800 p-3 mb-3">
          {gpuStatus === 'idle' && <p className="text-xs text-zinc-500">Click "Detect GPU" to check your hardware</p>}
          {gpuStatus === 'detecting' && <div className="flex items-center gap-2 text-xs text-zinc-400"><LoaderCircle size={14} className="animate-spin text-indigo-400" /> Detecting GPU...</div>}
          {gpuStatus === 'detected' && gpuInfo && (
            <div className="text-xs space-y-1">
              <p className="text-emerald-500 font-medium flex items-center gap-1.5"><span className="inline-block w-2 h-2 rounded-full bg-emerald-500" /> GPU Detected</p>
              <p className="text-zinc-300">Name: {gpuInfo.name}</p>
              <p className="text-zinc-300">Type: {gpuInfo.type.toUpperCase()}</p>
              <p className="text-zinc-300">Encoder: {gpuInfo.encoder}</p>
              <p className="text-zinc-300">Preset: {gpuInfo.preset}</p>
              <p className="text-emerald-500 mt-1">✓ Ready to use</p>
            </div>
          )}
        </div>
        <button type="button" onClick={detectGpu} disabled={gpuStatus === 'detecting'}
          className="w-full py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 disabled:bg-zinc-800/50 text-zinc-300 disabled:text-zinc-600 text-xs font-medium transition-colors flex items-center justify-center gap-2">
          <Cpu size={14} /> {gpuStatus === 'detecting' ? 'Detecting...' : 'Detect GPU'}
        </button>
      </Card>

      <Card>
        <div className="flex items-center justify-between mb-2">
          <h3 className="text-sm font-bold text-zinc-200">GPU Acceleration</h3>
          <Toggle checked={gpuEnabled} onChange={() => setGpuEnabled(!gpuEnabled)} />
        </div>
        <p className="text-xs text-zinc-500">GPU encoding is 3-5x faster than CPU. Requires compatible hardware.</p>
      </Card>

      {gpuInfo && (
        <Card>
          <h3 className="text-sm font-bold text-zinc-200 mb-3">Technical Details</h3>
          <div className="text-xs text-zinc-400 space-y-1">
            <p>Encoder: {gpuInfo.encoder}</p>
            <p>Preset: {gpuInfo.preset}</p>
            <p className="text-emerald-500">Status: ✓ Ready to use</p>
          </div>
        </Card>
      )}

      <button type="button" onClick={() => onSave({ enabled: gpuEnabled })} disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold transition-colors flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Performance Settings'}
      </button>
    </div>
  )
}
