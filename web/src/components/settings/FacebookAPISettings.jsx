import { useState, useEffect } from 'react'
import { CheckCircle, LoaderCircle, ExternalLink, XCircle } from 'lucide-react'
import { Card } from './shared'
import api from '../../services/api'

export default function FacebookAPISettings({ onSave, saving, initialData }) {
  const [appId, setAppId] = useState('')
  const [appSecret, setAppSecret] = useState('')
  const [pageToken, setPageToken] = useState('')
  const [connected, setConnected] = useState(false)
  const [checking, setChecking] = useState(true)

  useEffect(() => {
    if (!initialData) return
    if (initialData.app_id) setAppId(initialData.app_id)
    if (initialData.app_secret) setAppSecret(initialData.app_secret)
    if (initialData.page_token) setPageToken(initialData.page_token)
    api.getGpuStatus().then(() => {
      api.getSettings().then(({ data }) => {
        setConnected(!!data?.settings?.facebook?.page_token)
      }).catch(() => {})
    }).finally(() => setChecking(false))
  }, [])

  return (
    <div className="space-y-5">
      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-1">Facebook API Configuration</h3>
        <p className="text-xs text-zinc-500 mb-4">Connect your Facebook Page for Reels uploads.</p>
        <div className="flex items-center gap-2 mb-4">
          {checking ? <LoaderCircle size={14} className="animate-spin text-zinc-500" /> : connected ? (
            <span className="flex items-center gap-1 text-xs font-medium text-emerald-500"><CheckCircle size={14} /> Connected</span>
          ) : (
            <span className="flex items-center gap-1 text-xs font-medium text-red-400"><XCircle size={14} /> Not connected</span>
          )}
        </div>
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">App ID</label>
            <input type="text" value={appId} onChange={(e) => setAppId(e.target.value)} className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
          </div>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">App Secret</label>
            <input type="password" value={appSecret} onChange={(e) => setAppSecret(e.target.value)} className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
          </div>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Page Token</label>
            <input type="password" value={pageToken} onChange={(e) => setPageToken(e.target.value)} className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
          </div>
        </div>
      </Card>
      <button onClick={() => onSave({ app_id: appId, app_secret: appSecret, page_token: pageToken })} disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Facebook Settings'}
      </button>
    </div>
  )
}
