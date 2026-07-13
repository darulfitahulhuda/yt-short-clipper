import { useState, useEffect } from 'react'
import { CheckCircle, LoaderCircle, XCircle, Video } from 'lucide-react'
import { Card } from './shared'
import api from '../../services/api'

export default function YouTubeAPISettings({ onSave, saving, initialData }) {
  const [connected, setConnected] = useState(false)
  const [checking, setChecking] = useState(true)
  const [connecting, setConnecting] = useState(false)

  useEffect(() => {
    api.getSettings().then(({ data }) => {
      setConnected(!!data?.settings?.youtube?.connected)
    }).catch(() => {}).finally(() => setChecking(false))
  }, [])

  async function handleConnect() {
    setConnecting(true)
    try {
      await api.saveSettings({ youtube: { connected: true } })
      setConnected(true)
    } catch {} finally { setConnecting(false) }
  }

  async function handleDisconnect() {
    try {
      await api.saveSettings({ youtube: { connected: false } })
      setConnected(false)
    } catch {}
  }

  return (
    <div className="space-y-5">
      <Card>
        <div className="flex items-center gap-2.5 mb-4">
          <Video size={20} className="text-red-500" />
          <h3 className="text-sm font-bold text-zinc-200">YouTube Integration</h3>
        </div>
        <div className="flex items-center justify-between mb-4">
          <span className="text-xs text-zinc-400">Status:</span>
          {checking ? <LoaderCircle size={14} className="animate-spin text-zinc-500" /> : connected ? (
            <span className="flex items-center gap-1 text-xs font-medium text-emerald-500"><CheckCircle size={14} /> Connected</span>
          ) : (
            <span className="flex items-center gap-1 text-xs font-medium text-red-400"><XCircle size={14} /> Not connected</span>
          )}
        </div>
        {connected ? (
          <button type="button" onClick={handleDisconnect} className="w-full py-2.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-bold">Disconnect YouTube</button>
        ) : (
          <button type="button" onClick={handleConnect} disabled={connecting} className="w-full py-2.5 rounded-lg bg-red-600 hover:bg-red-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2">
            {connecting && <LoaderCircle size={14} className="animate-spin" />}
            {connecting ? 'Connecting...' : 'Connect YouTube'}
          </button>
        )}
      </Card>
    </div>
  )
}
