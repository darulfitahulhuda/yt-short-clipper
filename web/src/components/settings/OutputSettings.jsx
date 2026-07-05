import { useState, useEffect } from 'react'
import { FolderOutput, CheckCircle, LoaderCircle } from 'lucide-react'
import { Card } from './shared'

const FACE_TRACKING_OPTIONS = [
  { id: 'opencv', label: 'OpenCV (Fast)', desc: ['Crop to largest face', 'Faster processing', 'Recommended for most users'], warn: false },
  { id: 'mediapipe', label: 'MediaPipe (Smart)', desc: ['Crop to active speaker (lip movement)', 'More accurate speaker tracking'], warn: 'Slower processing (2-3x)' },
]

export default function OutputSettings({ onSave, saving, initialData }) {
  const [outputDir, setOutputDir] = useState('/Users/mac/clip/yt-short-clipper/output')
  const [faceTracking, setFaceTracking] = useState('opencv')

  useEffect(() => {
    if (!initialData) return
    if (initialData.output_dir) setOutputDir(initialData.output_dir)
    if (initialData.face_tracking_mode) setFaceTracking(initialData.face_tracking_mode)
  }, [initialData])

  return (
    <div className="space-y-5">
      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-1">Output Folder</h3>
        <p className="text-xs text-zinc-500 mb-3">Folder where video clips will be saved</p>
        <div className="flex gap-2">
          <input type="text" value={outputDir} onChange={(e) => setOutputDir(e.target.value)}
            className="flex-1 h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent" />
          <button type="button" className="px-4 h-9 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs font-medium transition-colors">Browse</button>
        </div>
        <button type="button" className="w-full mt-3 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs font-medium transition-colors flex items-center justify-center gap-2">
          <FolderOutput size={14} /> Open Output Folder
        </button>
      </Card>

      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-1">Face Tracking Mode</h3>
        <p className="text-xs text-zinc-500 mb-4">Choose how the video crops to speakers</p>
        <div className="space-y-3">
          {FACE_TRACKING_OPTIONS.map((opt) => (
            <button key={opt.id} type="button" onClick={() => setFaceTracking(opt.id)}
              className={`w-full text-left p-3.5 rounded-xl border transition-colors ${faceTracking === opt.id ? 'border-indigo-500 bg-indigo-600/10' : 'border-zinc-700 bg-zinc-800/50'}`}>
              <div className="flex items-start gap-3">
                <div className={`mt-0.5 w-4 h-4 rounded-full border-2 flex items-center justify-center shrink-0 ${faceTracking === opt.id ? 'border-indigo-500' : 'border-zinc-600'}`}>
                  {faceTracking === opt.id && <div className="w-2 h-2 rounded-full bg-indigo-500" />}
                </div>
                <div>
                  <p className="text-sm font-bold text-zinc-200">{opt.label}</p>
                  <ul className="mt-1 space-y-0.5">{opt.desc.map((d, i) => <li key={i} className="text-xs text-zinc-400">• {d}</li>)}</ul>
                  {opt.warn && <p className="text-xs text-amber-500 mt-1">⚠ {opt.warn}</p>}
                </div>
              </div>
            </button>
          ))}
        </div>
      </Card>

      <button type="button" onClick={() => onSave({ output_dir: outputDir, face_tracking_mode: faceTracking })} disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold transition-colors flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Output Settings'}
      </button>
    </div>
  )
}
