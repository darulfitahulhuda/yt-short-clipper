import { useState, useEffect, useRef, useCallback } from 'react'
import { useNavigate, useLocation, useParams } from 'react-router-dom'
import { ArrowLeft, LoaderCircle, Check, AlertCircle } from 'lucide-react'
import api from '../services/api'

const PROCESS_STEPS = [
  { id: 'download', label: 'Download' },
  { id: 'cut', label: 'Cut' },
  { id: 'portrait', label: 'Portrait' },
  { id: 'hook', label: 'Hook' },
  { id: 'captions', label: 'Captions' },
  { id: 'finish', label: 'Finish' },
]

const FIND_STEPS = [
  { id: 'subtitles', label: 'Subtitles' },
  { id: 'parse', label: 'Parse' },
  { id: 'analyze', label: 'Analyze' },
]

const THOUGHTS = [
  'Analyzing transcript structure...',
  'Scanning for viral patterns...',
  'Identifying emotional peaks...',
  'Ranking engagement signals...',
  'Synthesizing highlight candidates...',
  'Validating timing windows...',
  'Optimizing for short-form...',
  'Finalizing viral scores...',
]

const DONE_THOUGHTS = [
  'Highlights detected successfully',
  'All clips ready for review',
]

const DATA_SNIPPETS = [
  'Processing frame 142...',
  'Analyzing sentiment...',
  'Cross-referencing hooks...',
  'Optimizing clip boundaries...',
  'Indexing transcript tokens...',
  'Scoring virality matrix...',
  'Segmenting audio track...',
  'Aligning timestamp grid...',
  'Evaluating engagement curve...',
  'Mapping attention spans...',
]

function progressToStep(p, isFind) {
  if (isFind) {
    if (p < 0.2) return 0
    if (p < 0.5) return 1
    return 2
  }
  if (p < 0.12) return 0
  if (p < 0.25) return 1
  if (p < 0.45) return 2
  if (p < 0.60) return 3
  if (p < 0.80) return 4
  return 5
}

function StepDot({ status }) {
  if (status === 'done')
    return <div className="w-2.5 h-2.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(52,211,153,0.5)]" />
  if (status === 'active')
    return <div className="w-2.5 h-2.5 rounded-full bg-indigo-400 animate-pulse shadow-[0_0_12px_rgba(99,102,241,0.6)]" />
  return <div className="w-2.5 h-2.5 rounded-full bg-zinc-700" />
}

function StepBar({ steps, currentIndex, taskStatus }) {
  function stepStatus(idx) {
    const terminal = taskStatus === 'error' || taskStatus === 'cancelled'
    if (terminal) {
      if (idx < currentIndex) return 'done'
      if (idx === currentIndex) return 'error'
      return 'pending'
    }
    if (taskStatus === 'done') return 'done'
    if (idx < currentIndex) return 'done'
    if (idx === currentIndex && taskStatus !== 'pending') return 'active'
    return 'pending'
  }

  return (
    <div className="flex items-center justify-center gap-0">
      {steps.map((step, i) => (
        <div key={step.id} className="flex items-center">
          <div className="flex flex-col items-center gap-2">
            <StepDot status={stepStatus(i)} />
            <span className={`text-[10px] font-medium tracking-wider ${stepStatus(i) === 'active' ? 'text-indigo-300' :
                stepStatus(i) === 'done' ? 'text-emerald-400' :
                  'text-zinc-600'
              }`}>
              {step.label}
            </span>
          </div>
          {i < steps.length - 1 && (
            <div className={`w-16 sm:w-24 h-px mx-2 transition-all duration-700 ${stepStatus(i) === 'done'
                ? 'bg-gradient-to-r from-emerald-500 to-indigo-500'
                : stepStatus(i) === 'active'
                  ? 'bg-gradient-to-r from-indigo-500 to-zinc-700'
                  : 'bg-zinc-800'
              }`} />
          )}
        </div>
      ))}
    </div>
  )
}

function DataStream({ running }) {
  const [items, setItems] = useState([])
  const idxRef = useRef(0)

  useEffect(() => {
    if (!running) { setItems([]); return }
    const interval = setInterval(() => {
      const snippet = DATA_SNIPPETS[idxRef.current % DATA_SNIPPETS.length]
      idxRef.current++
      const id = Date.now() + Math.random()
      setItems(prev => [...prev.slice(-4), { id, text: snippet }])
      setTimeout(() => setItems(prev => prev.filter(i => i.id !== id)), 2000)
    }, 800)
    return () => clearInterval(interval)
  }, [running])

  if (!running) return null

  return (
    <div className="relative h-10 flex flex-col items-center justify-end overflow-hidden">
      {items.map((item, i) => (
        <p key={item.id}
          className="absolute text-[10px] font-mono text-zinc-600 transition-all duration-1000"
          style={{
            opacity: Math.max(0, 1 - (items.length - 1 - i) * 0.25),
            transform: `translateY(${-(items.length - 1 - i) * 14}px)`,
          }}>
          ▸ {item.text}
        </p>
      ))}
    </div>
  )
}

export default function ProcessingPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const { taskId: paramTaskId } = useParams()
  const taskId = location.state?.taskId || paramTaskId || null
  const mode = location.state?.mode || 'process'
  const isFindMode = mode === 'find' || location.pathname === '/dashboard/analyze'

  const [stepIndex, setStepIndex] = useState(0)
  const [percent, setPercent] = useState(0)
  const [status, setStatus] = useState('Initializing...')
  const [taskStatus, setTaskStatus] = useState('pending')
  const [cancelDisabled, setCancelDisabled] = useState(false)
  const [errorMsg, setErrorMsg] = useState(null)
  const [thought, setThought] = useState(THOUGHTS[0])
  const [thoughtIndex, setThoughtIndex] = useState(0)
  const [fade, setFade] = useState(true)
  const intervalRef = useRef(null)
  const findStartedRef = useRef(false)

  const steps = isFindMode ? FIND_STEPS : PROCESS_STEPS

  useEffect(() => {
    const thoughts = taskStatus === 'done' ? DONE_THOUGHTS : THOUGHTS
    const idx = setInterval(() => {
      setFade(false)
      setTimeout(() => {
        setThoughtIndex(p => (p + 1) % thoughts.length)
        setFade(true)
      }, 300)
    }, 2500)
    return () => clearInterval(idx)
  }, [taskStatus])

  useEffect(() => {
    const thoughts = taskStatus === 'done' ? DONE_THOUGHTS : THOUGHTS
    setThought(thoughts[thoughtIndex % thoughts.length])
  }, [thoughtIndex, taskStatus])

  useEffect(() => {
    if (!isFindMode || findStartedRef.current) return
    findStartedRef.current = true
    const { url, num_clips, subtitle_language, whisperFallback, whisperModel } = location.state || {}
    async function doFind() {
      setTaskStatus('running'); setStepIndex(0)
      await new Promise(r => setTimeout(r, 600))
      setStepIndex(1)
      await new Promise(r => setTimeout(r, 500))
      setStepIndex(2)
      setStatus('Starting...')
      setPercent(0)
      try {
        const resp = await fetch('http://localhost:8000/api/highlights/find-async', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ url, num_clips, subtitle_language, whisper_fallback: !!whisperFallback, whisper_model: whisperModel || 'whisper-1' }),
        })
        if (!resp.ok) {
          const errBody = await resp.text().catch(() => '')
          throw new Error(`HTTP ${resp.status}${errBody ? ': ' + errBody : ''}`)
        }
        const { task_id } = await resp.json()

        // Poll progress
        let done = false
        while (!done) {
          let pollData
          try {
            const { data } = await api.getStatus(task_id)
            pollData = data
          } catch (pollErr) {
            throw new Error(`Status poll failed: ${pollErr.message}`)
          }
          const pct = Math.round((pollData.progress || 0) * 100)
          setPercent(pct)
          setStatus(pollData.message || 'Processing...')
          // Show real step from backend progress
          if (pollData.progress < 0.15) setStepIndex(0)
          else if (pollData.progress < 0.6) setStepIndex(1)
          else setStepIndex(2)
          if (pollData.status === 'done') {
            setTaskStatus('done'); setStatus('✅ Highlights found!'); setCancelDisabled(true)
            await new Promise(r => setTimeout(r, 1500))
            navigate(`/dashboard/studio/${pollData.session_id || 'new'}/selection`, {
              state: {
                url, num_clips, subtitle_language,
                highlights: pollData.highlights || [],
                session_dir: pollData.session_dir || '',
              },
            })
            done = true
          } else if (pollData.status === 'error') {
            setTaskStatus('error'); setErrorMsg(pollData.error || 'Failed'); setStatus('❌ Failed'); setCancelDisabled(true)
            done = true
          } else if (pollData.status === 'cancelled') {
            setTaskStatus('error'); setErrorMsg('Cancelled'); setStatus('❌ Cancelled'); setCancelDisabled(true)
            done = true
          }
          if (!done) await new Promise(r => setTimeout(r, 1000))
        }
      } catch (err) {
        const msg = err.message || 'Failed'
        setTaskStatus('error'); setErrorMsg(msg); setStatus('❌ Failed'); setCancelDisabled(true)
      }
    }
    doFind()
  }, [isFindMode, navigate, location.state])

  useEffect(() => {
    if (isFindMode || !taskId) return
    async function poll() {
      try {
        const { data } = await api.getStatus(taskId)
        const pct = Math.round((data.progress || 0) * 100)
        setPercent(pct)
        setStatus(data.message || data.status)
        setTaskStatus(data.status)
        setStepIndex(progressToStep(data.progress || 0, false))
        if (data.status === 'done') {
          clearInterval(intervalRef.current); intervalRef.current = null
          setCancelDisabled(true)
          setTimeout(() => navigate(`/dashboard/studio/${taskId}/results`), 1200)
        } else if (data.status === 'error') {
          clearInterval(intervalRef.current); intervalRef.current = null
          setCancelDisabled(true); setErrorMsg(data.error || 'Unknown error'); setStatus('❌ Failed')
        } else if (data.status === 'cancelled') {
          clearInterval(intervalRef.current); intervalRef.current = null
          setCancelDisabled(true); setStatus('⚠️ Cancelled')
        } else { setCancelDisabled(false) }
      } catch { /* ignore */ }
    }
    poll()
    intervalRef.current = setInterval(poll, 1500)
    return () => { if (intervalRef.current) clearInterval(intervalRef.current) }
  }, [taskId, isFindMode, navigate])

  if (!taskId && !isFindMode) {
    return (
      <div className="min-h-screen bg-black text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col items-center justify-center gap-5 px-4"
        style={{ background: 'radial-gradient(ellipse at center, #18181b 0%, #000 100%)' }}>
        <div className="w-14 h-14 rounded-2xl bg-red-500/10 border border-red-500/20 flex items-center justify-center backdrop-blur-lg">
          <AlertCircle size={28} className="text-red-400" />
        </div>
        <div className="text-center">
          <h2 className="text-lg font-semibold text-white mb-1">No Task Running</h2>
          <p className="text-sm text-zinc-500 max-w-sm">Start processing from the Dashboard first.</p>
        </div>
        <button onClick={() => navigate('/')}
          className="px-8 py-3 rounded-xl bg-white/5 border border-white/10 hover:bg-white/10 text-sm font-medium transition-all text-zinc-300">
          ← Back to Dashboard
        </button>
      </div>
    )
  }

  const isDone = taskStatus === 'done'
  const isError = taskStatus === 'error' || taskStatus === 'cancelled'
  const isRunning = taskStatus === 'running'

  return (
    <div className="min-h-screen bg-black text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col relative overflow-hidden"
      style={{ background: 'radial-gradient(ellipse at 50% 28%, #1c1c24 0%, #000 70%)' }}>

      <div className="fixed inset-0 pointer-events-none opacity-[0.04]"
        style={{
          backgroundImage: 'radial-gradient(rgba(255,255,255,0.8) 0.5px, transparent 0.5px)',
          backgroundSize: '24px 24px',
        }} />

      <div className="fixed top-5 left-5 z-50 flex items-center gap-2">
        <button onClick={() => navigate(-1)}
          className="w-9 h-9 rounded-full bg-white/5 border border-white/10 flex items-center justify-center text-zinc-500 hover:text-white hover:bg-white/10 transition-all">
          <ArrowLeft size={15} />
        </button>
        <span className="text-[10px] text-zinc-600 hidden sm:block">Process runs in background</span>
      </div>

      <div className="fixed top-0 left-0 right-0 h-[2px] bg-zinc-900 z-50">
        <div className={`h-full transition-all duration-700 ease-out ${isDone ? 'bg-emerald-500 shadow-[0_0_12px_rgba(52,211,153,0.6)]' :
            isError ? 'bg-red-500 shadow-[0_0_12px_rgba(239,68,68,0.6)]' :
              'bg-gradient-to-r from-indigo-500 via-violet-500 to-indigo-500 shadow-[0_0_12px_rgba(99,102,241,0.5)]'
          }`} style={{ width: isDone || isError ? '100%' : `${Math.max(percent, 5)}%` }} />
      </div>

      <main className="flex-1 flex flex-col items-center justify-center px-6 py-12 relative z-10">
        <div className="flex flex-col items-center gap-8 max-w-lg w-full">
          <StepBar steps={steps} currentIndex={stepIndex} taskStatus={taskStatus} />

          {/* ── Percentage indicator ── */}
          {isRunning && (
            <div className="flex items-center gap-2">
              <div className="w-32 h-1 rounded-full bg-zinc-800 overflow-hidden">
                <div className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-violet-500 transition-all duration-700"
                  style={{ width: `${Math.max(percent, 2)}%` }} />
              </div>
              <span className="text-[11px] font-mono text-zinc-500 tabular-nums w-8 text-right">{percent}%</span>
            </div>
          )}

          <div className="relative flex items-center justify-center my-4">
            <div className={`absolute w-48 h-48 rounded-full blur-3xl transition-opacity duration-1000 ${isDone ? 'bg-emerald-500/20' : isError ? 'bg-red-500/20' : 'bg-indigo-500/20'
              }`} />
            <div className={`absolute w-36 h-36 rounded-full blur-2xl transition-opacity duration-700 ${isRunning ? 'bg-indigo-500/10 animate-pulse' :
                isDone ? 'bg-emerald-500/10' : 'bg-transparent'
              }`} />
            <div className={`absolute w-28 h-28 rounded-full animate-spin-slow ${isRunning ? 'opacity-60' : 'opacity-20'}`}
              style={{
                background: 'conic-gradient(from 0deg, transparent, rgba(99,102,241,0.4), transparent, rgba(168,85,247,0.4), transparent)',
                animation: 'spin 4s linear infinite',
              }} />
            <div className={`absolute w-20 h-20 rounded-full animate-spin-slower ${isRunning ? 'opacity-40' : 'opacity-10'}`}
              style={{
                background: 'conic-gradient(from 180deg, transparent, rgba(52,211,153,0.3), transparent, rgba(99,102,241,0.3), transparent)',
                animation: 'spin 6s linear infinite reverse',
              }} />
            <div className={`relative w-20 h-20 rounded-full bg-white/5 border border-white/10 backdrop-blur-xl flex items-center justify-center transition-all duration-700 ${isRunning ? 'animate-pulse shadow-[0_0_40px_rgba(99,102,241,0.25)]' :
                isDone ? 'shadow-[0_0_40px_rgba(52,211,153,0.25)]' : ''
              }`}>
              {isDone ? <Check size={32} className="text-emerald-400" /> :
                isError ? <AlertCircle size={32} className="text-red-400" /> :
                  <LoaderCircle size={32} className="text-indigo-300 animate-spin" />}
            </div>
          </div>

          <div className="h-8 flex items-center justify-center">
            <p className={`text-sm text-zinc-300 font-light tracking-wide text-center transition-opacity duration-300 ${fade ? 'opacity-100' : 'opacity-0'}`}>
              {thought}
            </p>
          </div>

          <DataStream running={isRunning && !isDone && !isError} />

          {errorMsg && (
            <div className="text-xs text-red-400/70 bg-red-500/5 border border-red-500/10 rounded-xl px-5 py-3 max-w-sm text-center font-mono">
              {errorMsg}
            </div>
          )}

          {isDone && <p className="text-[11px] text-zinc-600">Redirecting to results...</p>}
          {isError && (
            <button onClick={() => navigate('/')}
              className="text-xs text-zinc-500 hover:text-zinc-300 transition-colors py-2">
              ← Back to Dashboard
            </button>
          )}
          {isRunning && (
            <p className="text-[10px] text-zinc-700">You can safely leave — we'll notify you when it's done</p>
          )}
        </div>
      </main>

      {!taskId && !isFindMode && (
        <div className="fixed bottom-6 left-1/2 -translate-x-1/2 flex items-center gap-3">
          <button onClick={() => {
            setTaskStatus('running'); setStepIndex(0)
            setTimeout(() => setStepIndex(1), 1200)
            setTimeout(() => setStepIndex(2), 2400)
            setTimeout(() => setStepIndex(3), 3600)
            setTimeout(() => setStepIndex(4), 4800)
            setTimeout(() => { setTaskStatus('done'); setCancelDisabled(true) }, 6000)
          }}
            className="px-4 py-2 rounded-xl bg-white/5 border border-white/10 text-zinc-500 hover:text-zinc-300 text-xs transition-all">
            ▶ Simulate
          </button>
          <button onClick={() => { setTaskStatus('error'); setErrorMsg('Simulated error'); setCancelDisabled(true) }}
            className="px-4 py-2 rounded-xl bg-white/5 border border-white/10 text-zinc-500 hover:text-zinc-300 text-xs transition-all">
            ⚠ Error
          </button>
        </div>
      )}

      <style>{`
        @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
        @keyframes spin-slow { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
        @keyframes spin-slower { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
      `}</style>
    </div>
  )
}
