import { useState, useEffect, useRef, useCallback } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { ArrowLeft, LoaderCircle, CheckCircle2, XCircle, FolderOpen, Monitor } from 'lucide-react'
import api from '../services/api'

const STEPS = [
  { id: 'download', label: 'Downloading Video' },
  { id: 'transcribe', label: 'AI Transcription' },
  { id: 'highlights', label: 'Finding Highlights' },
]

function stepFromProgress(p) {
  if (p < 0.3) return 0
  if (p < 0.6) return 1
  return 2
}

function StepCard({ step, index, status: stepStatus }) {
  const isPending = stepStatus === 'pending'
  const isActive = stepStatus === 'active'
  const isDone = stepStatus === 'done'
  const isError = stepStatus === 'error'

  let circle
  if (isDone) {
    circle = (
      <div className="w-9 h-9 rounded-full bg-emerald-600 flex items-center justify-center shadow-lg shadow-emerald-600/30">
        <CheckCircle2 size={16} className="text-white" />
      </div>
    )
  } else if (isError) {
    circle = (
      <div className="w-9 h-9 rounded-full bg-red-600 flex items-center justify-center shadow-lg shadow-red-600/30">
        <XCircle size={16} className="text-white" />
      </div>
    )
  } else if (isActive) {
    circle = (
      <div className="w-9 h-9 rounded-full bg-indigo-600 flex items-center justify-center shadow-lg shadow-indigo-600/30 animate-pulse">
        <LoaderCircle size={16} className="text-white animate-spin" />
      </div>
    )
  } else {
    circle = (
      <div className="w-9 h-9 rounded-full bg-zinc-700 flex items-center justify-center">
        <span className="text-xs font-bold text-zinc-400">{index + 1}</span>
      </div>
    )
  }

  return (
    <div
      className={`flex-1 rounded-xl border p-4 transition-all ${
        isActive
          ? 'border-indigo-600/50 bg-indigo-600/10'
          : isDone
            ? 'border-emerald-700/50 bg-emerald-900/10'
            : isError
              ? 'border-red-700/50 bg-red-900/10'
              : 'border-zinc-800 bg-zinc-900'
      }`}
    >
      <div className="flex flex-col items-center text-center gap-2">
        {circle}
        <div>
          <p className={`text-xs font-bold ${
            isActive ? 'text-indigo-400' : isDone ? 'text-emerald-400' : isError ? 'text-red-400' : 'text-zinc-400'
          }`}>
            {step.label}
          </p>
          <p className={`text-[10px] mt-0.5 ${
            isActive ? 'text-indigo-500' : isDone ? 'text-emerald-600' : isError ? 'text-red-500' : 'text-zinc-600'
          }`}>
            {isDone ? 'Complete' : isActive ? 'Processing...' : isError ? 'Failed' : 'Waiting...'}
          </p>
        </div>
      </div>
    </div>
  )
}

export default function ProcessingPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const taskId = location.state?.taskId

  const [stepIndex, setStepIndex] = useState(0)
  const [status, setStatus] = useState('Initializing...')
  const [taskStatus, setTaskStatus] = useState('pending') // pending | running | done | error | cancelled
  const [cancelDisabled, setCancelDisabled] = useState(false)
  const [backDisabled, setBackDisabled] = useState(true)
  const [openDisabled, setOpenDisabled] = useState(true)
  const [browseDisabled, setBrowseDisabled] = useState(true)
  const [errorMsg, setErrorMsg] = useState(null)
  const intervalRef = useRef(null)

  // ── Polling ──────────────────────────────────────────────────────
  useEffect(() => {
    if (!taskId) return

    async function poll() {
      try {
        const { data } = await api.getStatus(taskId)
        setStatus(data.message || data.status)
        setTaskStatus(data.status)
        setStepIndex(stepFromProgress(data.progress || 0))

        if (data.status === 'done') {
          clearInterval(intervalRef.current)
          intervalRef.current = null
          setCancelDisabled(true)
          setBackDisabled(false)
          setOpenDisabled(false)
          setBrowseDisabled(false)
          setTimeout(() => navigate('/results', { state: { taskId } }), 1500)
        } else if (data.status === 'error') {
          clearInterval(intervalRef.current)
          intervalRef.current = null
          setCancelDisabled(true)
          setBackDisabled(false)
          setErrorMsg(data.error || 'Unknown error')
          setStatus(data.message || '❌ Processing failed')
        } else if (data.status === 'cancelled') {
          clearInterval(intervalRef.current)
          intervalRef.current = null
          setCancelDisabled(true)
          setBackDisabled(false)
          setStatus('⚠️ Cancelled by user')
        } else {
          setCancelDisabled(false)
        }
      } catch (err) {
        console.error('[Processing] Poll error:', err)
        setStatus('⚠️ Lost connection to server')
      }
    }

    poll()
    intervalRef.current = setInterval(poll, 1500)

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current)
    }
  }, [taskId, navigate])

  // ── Cancel ───────────────────────────────────────────────────────
  const handleCancel = useCallback(async () => {
    if (!taskId) return
    try {
      await api.cancelTask(taskId)
      setStatus('⚠️ Cancelled by user')
      setCancelDisabled(true)
      setBackDisabled(false)
    } catch {
      setStatus('⚠️ Cancel request failed')
    }
  }, [taskId])

  // ── Step status helper ───────────────────────────────────────────
  function stepStatus(idx) {
    const terminal = taskStatus === 'error' || taskStatus === 'cancelled'
    if (terminal) {
      if (idx < stepIndex) return 'done'
      if (idx === stepIndex) return 'error'
      return 'pending'
    }
    if (taskStatus === 'done') return 'done'
    if (idx < stepIndex) return 'done'
    if (idx === stepIndex && taskStatus !== 'pending') return 'active'
    return 'pending'
  }

  // ── Render ───────────────────────────────────────────────────────
  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      <header className="flex items-center gap-3 px-4 sm:px-6 lg:px-8 py-4 border-b border-zinc-800">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
        >
          <ArrowLeft size={20} />
        </button>
        <h1 className="text-lg font-bold text-white sm:text-xl">🎬 Processing</h1>
        {taskId && (
          <span className="ml-auto text-[10px] text-zinc-600 font-mono">{taskId}</span>
        )}
      </header>

      <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6">
        <div className="max-w-3xl mx-auto space-y-6">
          {/* Progress */}
          <div className="bg-zinc-900 rounded-xl border border-zinc-800 p-5">
            <h2 className="text-xs font-bold text-zinc-300 uppercase tracking-wider mb-4">Progress</h2>
            <div className="flex gap-3">
              {STEPS.map((step, i) => (
                <StepCard key={step.id} step={step} index={i} status={stepStatus(i)} />
              ))}
            </div>
          </div>

          {/* Status */}
          <div className="bg-zinc-900 rounded-xl border border-zinc-800 p-5">
            <p className="text-sm text-zinc-200 text-center leading-relaxed">{status}</p>
            {taskStatus === 'pending' && (
              <p className="text-xs text-zinc-500 text-center mt-2">Waiting for backend to start...</p>
            )}
          </div>

          {/* Actions */}
          <div className="space-y-3">
            <div className="flex gap-3">
              <button
                type="button"
                onClick={handleCancel}
                disabled={cancelDisabled || !taskId}
                className={`flex-1 h-12 rounded-xl text-sm font-bold transition-colors flex items-center justify-center gap-2 ${
                  cancelDisabled || !taskId
                    ? 'bg-zinc-800 text-zinc-600 cursor-not-allowed'
                    : 'bg-red-600 hover:bg-red-700 text-white'
                }`}
              >
                <XCircle size={16} />
                Cancel
              </button>
              <button
                type="button"
                onClick={() => navigate(-1)}
                disabled={backDisabled}
                className={`flex-1 h-12 rounded-xl text-sm font-bold transition-colors flex items-center justify-center gap-2 ${
                  backDisabled
                    ? 'bg-zinc-800 text-zinc-600 cursor-not-allowed'
                    : 'bg-zinc-700 hover:bg-zinc-600 text-zinc-200'
                }`}
              >
                <ArrowLeft size={16} />
                Back
              </button>
            </div>
            <div className="flex gap-3">
              <button
                type="button"
                disabled={openDisabled}
                className={`flex-1 h-12 rounded-xl text-sm font-bold transition-colors flex items-center justify-center gap-2 ${
                  openDisabled
                    ? 'bg-zinc-800 text-zinc-600 cursor-not-allowed'
                    : 'bg-zinc-700 hover:bg-zinc-600 text-zinc-200'
                }`}
              >
                <FolderOpen size={16} />
                Open Output
              </button>
              <button
                type="button"
                disabled={browseDisabled}
                onClick={() => navigate('/results')}
                className={`flex-1 h-12 rounded-xl text-sm font-bold transition-colors flex items-center justify-center gap-2 ${
                  browseDisabled
                    ? 'bg-zinc-800 text-zinc-600 cursor-not-allowed'
                    : 'bg-emerald-600 hover:bg-emerald-700 text-white'
                }`}
              >
                <Monitor size={16} />
                Browse Videos
              </button>
            </div>
          </div>

          {/* Error detail */}
          {errorMsg && (
            <p className="text-[11px] text-red-500 text-center">Error: {errorMsg}</p>
          )}

          {/* Dev simulation (visible only without a real taskId) */}
          {!taskId && (
            <div className="pt-4 border-t border-zinc-800">
              <p className="text-xs text-zinc-600 text-center mb-3">No task running — use dev simulators</p>
              <div className="flex gap-3">
                <button
                  type="button"
                  onClick={() => {
                    setStatus('Downloading...')
                    setTaskStatus('running')
                    setStepIndex(0)
                    setTimeout(() => setStepIndex(1), 1500)
                    setTimeout(() => {
                      setStepIndex(2)
                      setStatus('Finding highlights...')
                    }, 3000)
                    setTimeout(() => {
                      setTaskStatus('done')
                      setStatus('✅ All clips created!')
                      setCancelDisabled(true)
                      setBackDisabled(false)
                    }, 4500)
                  }}
                  className="flex-1 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-400 text-[11px] font-medium transition-colors"
                >
                  ▶ Simulate Complete
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setTaskStatus('error')
                    setStatus('❌ Failed')
                    setErrorMsg('Connection timeout')
                    setCancelDisabled(true)
                    setBackDisabled(false)
                  }}
                  className="flex-1 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-400 text-[11px] font-medium transition-colors"
                >
                  ⚠ Simulate Error
                </button>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  )
}
