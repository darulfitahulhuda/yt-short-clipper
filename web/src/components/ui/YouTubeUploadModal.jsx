import { useState } from 'react'
import { X, LoaderCircle } from 'lucide-react'

export default function YouTubeUploadModal({ isOpen, onClose, clip, onUpload, uploading }) {
  const [title, setTitle] = useState(clip?.title || '')
  const [desc, setDesc] = useState(clip?.hook_text || '')
  const [privacy, setPrivacy] = useState('private')
  const [scheduleDate, setScheduleDate] = useState('')
  const [scheduleTime, setScheduleTime] = useState('')

  if (!isOpen) return null

  async function handleConfirm() {
    if (!title.trim()) return
    await onUpload({
      video_path: clip?.video_path || '',
      title: title.trim(),
      description: desc.trim(),
      tags: ['shorts'],
      privacy_status: privacy,
      schedule_time: scheduleDate && scheduleTime ? `${scheduleDate}T${scheduleTime}` : '',
    })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={onClose}>
      <div className="bg-zinc-900 border border-zinc-700 rounded-2xl shadow-2xl w-full max-w-md mx-4 max-h-[85vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between p-5 border-b border-zinc-800">
          <h2 className="text-base font-bold text-white">⬆️ Upload to YouTube</h2>
          <button type="button" onClick={onClose} className="p-1 rounded-lg text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800"><X size={18} /></button>
        </div>
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Title</label>
            <input type="text" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={100} className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
            <p className="text-[10px] text-zinc-500 mt-0.5">{title.length}/100</p>
          </div>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Description</label>
            <textarea value={desc} onChange={(e) => setDesc(e.target.value)} rows={4} className="w-full px-3 py-2 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-y" />
          </div>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-2">Privacy</label>
            <div className="flex gap-3">
              {['public', 'unlisted', 'private'].map((p) => (
                <label key={p} className="flex items-center gap-1.5 cursor-pointer">
                  <input type="radio" name="privacy" value={p} checked={privacy === p} onChange={() => setPrivacy(p)} className="accent-indigo-500" />
                  <span className="text-xs text-zinc-300 capitalize">{p}</span>
                </label>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Schedule (optional)</label>
            <div className="flex gap-2">
              <input type="date" value={scheduleDate} onChange={(e) => setScheduleDate(e.target.value)} className="flex-1 h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
              <input type="time" value={scheduleTime} onChange={(e) => setScheduleTime(e.target.value)} className="w-28 h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
            </div>
          </div>
        </div>
        <div className="flex gap-3 p-5 border-t border-zinc-800">
          <button type="button" onClick={onClose} className="flex-1 py-2.5 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm font-medium">Cancel</button>
          <button type="button" onClick={handleConfirm} disabled={uploading || !title.trim()} className="flex-1 py-2.5 rounded-xl bg-red-600 hover:bg-red-700 disabled:bg-zinc-700 text-white text-sm font-bold flex items-center justify-center gap-2">
            {uploading && <LoaderCircle size={14} className="animate-spin" />}
            {uploading ? 'Uploading...' : 'Upload'}
          </button>
        </div>
      </div>
    </div>
  )
}
