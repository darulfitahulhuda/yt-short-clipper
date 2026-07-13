import { useRender } from '../contexts/RenderContext'
import { LoaderCircle, CheckCircle2, XCircle, X, Download } from 'lucide-react'

export default function RenderProgressToast() {
  const { activeJob, dismiss } = useRender()

  if (!activeJob) return null

  const { progress, status, message, mediaUrl } = activeJob
  const isDone = status === 'done'
  const isError = status === 'error'
  const isActive = status === 'running' || status === 'pending'

  return (
    <div className="fixed bottom-6 right-6 z-50 w-80 animate-in slide-in-from-right-10 duration-300">
      <div className="bg-zinc-900 border border-zinc-800/80 rounded-xl shadow-2xl p-4 space-y-3">

        {/* Dismiss button */}
        <button onClick={dismiss} className="absolute top-3 right-3 p-0.5 rounded-md text-zinc-600 hover:text-zinc-300 transition-colors">
          <X size={14} />
        </button>

        {/* Icon + title */}
        <div className="flex items-center gap-2.5 pr-5">
          {isDone ? (
            <CheckCircle2 size={18} className="text-emerald-400 shrink-0" />
          ) : isError ? (
            <XCircle size={18} className="text-red-400 shrink-0" />
          ) : (
            <LoaderCircle size={18} className="animate-spin text-indigo-400 shrink-0" />
          )}
          <span className={`text-sm font-semibold ${
            isDone ? 'text-emerald-300' : isError ? 'text-red-300' : 'text-white'
          }`}>
            {isDone ? 'Render Complete' : isError ? 'Render Failed' : 'Rendering…'}
          </span>
        </div>

        {/* Progress bar (active) */}
        {isActive && (
          <div className="space-y-1.5">
            <div className="w-full bg-zinc-800 rounded-full h-2 overflow-hidden">
              <div className="h-full bg-gradient-to-r from-indigo-500 to-purple-500 rounded-full transition-all duration-500 ease-out"
                style={{ width: `${Math.max(progress, 2)}%` }} />
            </div>
            <div className="flex justify-between text-[10px] text-zinc-500">
              <span className="truncate max-w-[200px]">{message || 'Processing…'}</span>
              <span className="font-mono tabular-nums shrink-0">{progress}%</span>
            </div>
          </div>
        )}

        {/* Error detail */}
        {isError && message && (
          <p className="text-[11px] text-red-400/80 leading-relaxed">{message}</p>
        )}

        {/* Download button */}
        {isDone && mediaUrl && (
          <a href={`http://localhost:8000${mediaUrl}`} target="_blank" rel="noopener noreferrer"
            className="inline-flex items-center justify-center gap-1.5 w-full py-2 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white transition-all">
            <Download size={13} /> Download Video
          </a>
        )}
      </div>
    </div>
  )
}
