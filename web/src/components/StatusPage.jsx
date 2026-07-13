import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Clock, CheckCircle2, XCircle, LoaderCircle, Download, ArrowLeft, RefreshCw } from 'lucide-react'

function fmtTime(ts) {
  if (!ts) return '—'
  const d = new Date(ts * 1000)
  return d.toLocaleTimeString()
}

function badge(status) {
  switch (status) {
    case 'done':
      return { bg: 'bg-emerald-600/20 text-emerald-400 border-emerald-500/30', icon: <CheckCircle2 size={13} />, label: 'Completed' }
    case 'error':
      return { bg: 'bg-red-600/20 text-red-400 border-red-500/30', icon: <XCircle size={13} />, label: 'Failed' }
    case 'running':
    case 'pending':
      return { bg: 'bg-blue-600/20 text-blue-400 border-blue-500/30', icon: <LoaderCircle size={13} className="animate-spin" />, label: status }
    default:
      return { bg: 'bg-zinc-600/20 text-zinc-400 border-zinc-500/30', icon: null, label: status }
  }
}

export default function StatusPage() {
  const navigate = useNavigate()
  const [jobs, setJobs] = useState([])
  const [loading, setLoading] = useState(true)

  async function fetchJobs() {
    try {
      const resp = await fetch('http://localhost:8000/api/render-jobs')
      if (resp.ok) {
        const d = await resp.json()
        setJobs(d.jobs || [])
      }
    } catch { /* silent */ }
    setLoading(false)
  }

  useEffect(() => {
    fetchJobs()
    const interval = setInterval(fetchJobs, 2500)
    return () => clearInterval(interval)
  }, [])

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif]">
      <div className="max-w-4xl mx-auto px-4 py-8">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-4">
            <button onClick={() => navigate(-1)} className="p-2 rounded-lg text-zinc-500 hover:text-white hover:bg-zinc-800 transition-all">
              <ArrowLeft size={18} />
            </button>
            <div>
              <h1 className="text-xl font-bold text-white">Render Jobs</h1>
              <p className="text-xs text-zinc-500 mt-0.5">All video rendering tasks across sessions</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <button onClick={fetchJobs} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs font-medium transition-colors">
              <RefreshCw size={13} /> Refresh
            </button>
            <span className="flex items-center gap-1.5 text-[11px] text-zinc-600"><Clock size={12} /> 2.5s</span>
          </div>
        </div>

        {/* Content */}
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <LoaderCircle size={28} className="animate-spin text-zinc-600" />
          </div>
        ) : jobs.length === 0 ? (
          <div className="text-center py-20 text-zinc-600">
            <p className="text-sm">No render jobs yet</p>
            <p className="text-xs mt-1">Export a clip from the Video Studio to see it here</p>
          </div>
        ) : (
          <div className="space-y-3">
            {jobs.map(job => {
              const b = badge(job.status)
              const pct = Math.round((job.progress || 0) * 100)
              const isActive = job.status === 'running' || job.status === 'pending'
              return (
                <div key={job.id} className="bg-zinc-900/60 border border-zinc-800/60 rounded-xl p-4 transition-all hover:border-zinc-700">
                  <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-sm font-semibold text-white truncate font-mono">{job.id}</span>
                        <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold border ${b.bg}`}>
                          {b.icon} {b.label}
                        </span>
                      </div>
                      <div className="flex items-center gap-3 text-[11px] text-zinc-500 flex-wrap">
                        <span>{job.type || 'render'}</span>
                        <span>•</span>
                        <span>{fmtTime(job.created_at)}</span>
                        {job.message && (
                          <>
                            <span>•</span>
                            <span className="text-zinc-400 truncate max-w-[200px]">{job.message}</span>
                          </>
                        )}
                      </div>
                    </div>

                    <div className="shrink-0 flex items-center gap-2">
                      {job.status === 'done' && job.media_url && (
                        <a href={`http://localhost:8000${job.media_url}`} target="_blank" rel="noopener noreferrer"
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[11px] font-semibold bg-indigo-600/20 border border-indigo-500/30 text-indigo-300 hover:bg-indigo-600/30 transition-all">
                          <Download size={12} /> Download
                        </a>
                      )}
                      {isActive && (
                        <span className="text-xs font-mono text-zinc-500 min-w-[40px] text-right">{pct}%</span>
                      )}
                    </div>
                  </div>

                  {isActive && (
                    <div className="mt-3 w-full bg-zinc-800 rounded-full h-1.5 overflow-hidden">
                      <div className="h-full bg-gradient-to-r from-indigo-500 to-purple-500 rounded-full transition-all duration-500 ease-out"
                        style={{ width: `${Math.max(pct, 2)}%` }} />
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
