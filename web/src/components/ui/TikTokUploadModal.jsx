import { useState } from 'react'
import { X, LoaderCircle, AlertTriangle } from 'lucide-react'

const PRIVACY_OPTIONS = ['SELF_ONLY', 'MUTUAL_FOLLOW_FRIENDS', 'FOLLOWER_OF_CREATOR', 'PUBLIC_TO_EVERYONE']

export default function TikTokUploadModal({ isOpen, onClose, clip, onUpload, uploading }) {
  const [caption, setCaption] = useState(clip?.hook_text || '')
  const [privacy, setPrivacy] = useState('SELF_ONLY')
  const [allowComments, setAllowComments] = useState(true)
  const [allowDuet, setAllowDuet] = useState(true)
  const [allowStitch, setAllowStitch] = useState(true)

  if (!isOpen) return null

  async function handleConfirm() {
    if (!caption.trim()) return
    await onUpload({
      video_path: clip?.video_path || '',
      caption: caption.trim(),
      privacy_level: privacy,
      allow_comments: allowComments,
      allow_duet: allowDuet,
      allow_stitch: allowStitch,
    })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={onClose}>
      <div className="bg-zinc-900 border border-zinc-700 rounded-2xl shadow-2xl w-full max-w-md mx-4 max-h-[85vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between p-5 border-b border-zinc-800">
          <h2 className="text-base font-bold text-white">🎵 Upload to TikTok</h2>
          <button type="button" onClick={onClose} className="p-1 rounded-lg text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800"><X size={18} /></button>
        </div>
        <div className="p-4 mx-5 mt-2 rounded-xl bg-orange-900/30 border border-orange-800/40 flex items-start gap-2">
          <AlertTriangle size={14} className="text-orange-400 mt-0.5 shrink-0" />
          <p className="text-xs text-orange-300">TikTok Sandbox Mode — video will be saved as a private draft.</p>
        </div>
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          <div>
            <div className="flex items-center justify-between mb-1"><label className="text-xs font-bold text-zinc-300">Caption</label><span className="text-[10px] text-zinc-500">{caption.length}/150</span></div>
            <textarea value={caption} onChange={(e) => setCaption(e.target.value)} maxLength={150} rows={3} className="w-full px-3 py-2 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-y" />
          </div>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Privacy</label>
            <select value={privacy} onChange={(e) => setPrivacy(e.target.value)} className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500">
              {PRIVACY_OPTIONS.map((o) => <option key={o} value={o}>{o.replace(/_/g, ' ')}</option>)}
            </select>
          </div>
          <div className="space-y-2">
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={allowComments} onChange={() => setAllowComments(!allowComments)} className="accent-indigo-500" />
              <span className="text-xs text-zinc-300">Allow Comments</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={allowDuet} onChange={() => setAllowDuet(!allowDuet)} className="accent-indigo-500" />
              <span className="text-xs text-zinc-300">Allow Duet</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={allowStitch} onChange={() => setAllowStitch(!allowStitch)} className="accent-indigo-500" />
              <span className="text-xs text-zinc-300">Allow Stitch</span>
            </label>
          </div>
        </div>
        <div className="flex gap-3 p-5 border-t border-zinc-800">
          <button type="button" onClick={onClose} className="flex-1 py-2.5 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm font-medium">Cancel</button>
          <button type="button" onClick={handleConfirm} disabled={uploading || !caption.trim()} className="flex-1 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:bg-zinc-700 text-white text-sm font-bold flex items-center justify-center gap-2">
            {uploading && <LoaderCircle size={14} className="animate-spin" />}
            {uploading ? 'Uploading...' : 'Upload to TikTok'}
          </button>
        </div>
      </div>
    </div>
  )
}
