import { useState, useEffect } from 'react'
import { CheckCircle, LoaderCircle, ExternalLink, Eye, EyeOff } from 'lucide-react'
import { Card } from './shared'

export default function SocialApiSettings({ onSave, saving, initialData }) {
  const [accessKey, setAccessKey] = useState('')
  const [secretKey, setSecretKey] = useState('')
  const [showSecret, setShowSecret] = useState(false)

  useEffect(() => {
    if (!initialData) return
    if (initialData.access_key) setAccessKey(initialData.access_key)
    if (initialData.secret_key) setSecretKey(initialData.secret_key)
  }, [initialData])

  return (
    <div className="space-y-5">
      <div className="bg-emerald-900/30 border border-emerald-800/40 rounded-xl p-4">
        <h3 className="text-sm font-bold text-emerald-400 mb-2">Why Use Repliz?</h3>
        <ul className="text-xs text-emerald-300/80 space-y-1">
          <li>• Upload to ALL platforms at once (YouTube, TikTok, Instagram, Facebook)</li>
          <li>• Official API integration — safe from bans</li>
          <li>• No need for complex Google Console or TikTok Developer setup</li>
          <li>• Schedule posts in advance across all platforms</li>
          <li>• Affordable: Only $1.74/month (29,000 IDR) for Premium plan</li>
        </ul>
      </div>

      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-1">Don't Have a Repliz Account Yet?</h3>
        <p className="text-xs text-zinc-500 mb-3">Sign up now and get started with multi-platform scheduling.</p>
        <button type="button" className="w-full py-2.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors flex items-center justify-center gap-2">
          <ExternalLink size={14} /> Sign Up for Repliz
        </button>
      </Card>

      <Card>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-bold text-zinc-200">API Configuration</h3>
          {accessKey && secretKey ? (
            <span className="text-xs font-medium text-emerald-500 flex items-center gap-1"><CheckCircle size={12} /> Configured</span>
          ) : (
            <span className="text-xs text-zinc-500">Not configured</span>
          )}
        </div>
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Access Key</label>
            <input type="text" value={accessKey} onChange={(e) => setAccessKey(e.target.value)} placeholder="Enter your Repliz Access Key"
              className="w-full h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent" />
          </div>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Secret Key</label>
            <div className="relative">
              <input type={showSecret ? 'text' : 'password'} value={secretKey} onChange={(e) => setSecretKey(e.target.value)} placeholder="Enter your Repliz Secret Key"
                className="w-full h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent pr-8" />
              <button type="button" onClick={() => setShowSecret(!showSecret)} className="absolute right-2 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-zinc-300">
                {showSecret ? <EyeOff size={14} /> : <Eye size={14} />}
              </button>
            </div>
          </div>
        </div>
      </Card>

      <button type="button" onClick={() => onSave({ access_key: accessKey, secret_key: secretKey })} disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold transition-colors flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Repliz Settings'}
      </button>
    </div>
  )
}
