import { useState, useEffect, useRef } from 'react'
import { Video, CheckCircle2, XCircle } from 'lucide-react'

export default function ClipResultCard({ clip, onPlay, children, status }) {
  const [thumbnailUrl, setThumbnailUrl] = useState(null)

  useEffect(() => {
    const videoPath = clip?.video_path || clip?.folder || ''
    if (!videoPath) return
    const video = document.createElement('video')
    video.muted = true; video.crossOrigin = 'anonymous'; video.preload = 'auto'
    const handleLoaded = () => { try { video.currentTime = 1 } catch {} }
    const handleSeeked = () => {
      try {
        const canvas = document.createElement('canvas')
        canvas.width = 140; canvas.height = 80
        canvas.getContext('2d')?.drawImage(video, 0, 0, 140, 80)
        setThumbnailUrl(canvas.toDataURL('image/jpeg', 0.7))
      } catch {}
      video.remove()
    }
    video.addEventListener('loadedmetadata', handleLoaded)
    video.addEventListener('seeked', handleSeeked)
    video.addEventListener('error', () => { video.remove() })
    video.src = videoPath; video.load()
    return () => { video.pause(); video.removeAttribute('src'); video.load() }
  }, [clip?.video_path, clip?.folder])

  const statusEl = status === 'uploaded' ? (
    <span className="flex items-center gap-1 text-[10px] font-medium text-emerald-500"><CheckCircle2 size={10} /> Uploaded ✓</span>
  ) : status === 'failed' ? (
    <span className="flex items-center gap-1 text-[10px] font-medium text-red-400"><XCircle size={10} /> Failed ✗</span>
  ) : status === 'processing' ? (
    <span className="flex items-center gap-1 text-[10px] font-medium text-amber-400">⏳ Processing...</span>
  ) : null

  return (
    <div className="bg-zinc-900 rounded-xl border border-zinc-800 p-3">
      <div className="flex items-center gap-4">
        <div className="w-[140px] h-[80px] shrink-0 rounded-lg bg-zinc-800 flex items-center justify-center border border-zinc-700 overflow-hidden">
          {thumbnailUrl ? <img src={thumbnailUrl} alt={clip?.title || ''} className="w-full h-full object-cover rounded-lg" /> : <Video size={24} className="text-zinc-600" />}
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <h4 className="text-sm font-bold text-white truncate">{clip?.title || 'Untitled'}</h4>
            {statusEl}
          </div>
          <p className="text-xs text-zinc-400 truncate mt-0.5">{clip?.hook_text || ''}</p>
          <p className="text-[11px] text-zinc-500 mt-0.5">Duration: {clip?.duration || '—'}s</p>
        </div>
        {children && <div className="flex flex-wrap items-center gap-1.5 shrink-0">{children}</div>}
      </div>
    </div>
  )
}
