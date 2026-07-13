import { createContext, useContext, useState, useEffect, useRef, useCallback } from 'react'

const RenderContext = createContext(null)

export function RenderProvider({ children }) {
  const [activeJob, setActiveJob] = useState(null)   // { jobId, sessionId, progress, status, message, mediaUrl }
  const intervalRef = useRef(null)

  const stopPolling = useCallback(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current)
      intervalRef.current = null
    }
  }, [])

  const startRender = useCallback((jobId, sessionId) => {
    stopPolling()
    setActiveJob({ jobId, sessionId, progress: 0, status: 'pending', message: 'Starting...', mediaUrl: '' })

    intervalRef.current = setInterval(async () => {
      try {
        const resp = await fetch(`http://localhost:8000/api/status/${jobId}`)
        if (!resp.ok) throw new Error('Status fetch failed')
        const task = await resp.json()

        setActiveJob(prev => ({
          ...prev,
          progress: Math.round((task.progress || 0) * 100),
          status: task.status || 'pending',
          message: task.message || '',
          mediaUrl: task.media_url || '',
        }))

        if (task.status === 'done' || task.status === 'error') {
          stopPolling()
        }
      } catch {
        stopPolling()
      }
    }, 1200)
  }, [stopPolling])

  const dismiss = useCallback(() => {
    stopPolling()
    setActiveJob(null)
  }, [stopPolling])

  // Cleanup on unmount
  useEffect(() => {
    return () => stopPolling()
  }, [stopPolling])

  return (
    <RenderContext.Provider value={{ activeJob, startRender, dismiss }}>
      {children}
    </RenderContext.Provider>
  )
}

export function useRender() {
  const ctx = useContext(RenderContext)
  if (!ctx) throw new Error('useRender must be used within RenderProvider')
  return ctx
}
