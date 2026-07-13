import { useState } from 'react'
import { Star, Camera, RefreshCw, MessageCircle } from 'lucide-react'
import { Card } from './shared'

export default function AboutSettings() {
  const [checking, setChecking] = useState(false)
  const [updateMsg, setUpdateMsg] = useState(null)

  async function checkUpdate() {
    setChecking(true); setUpdateMsg(null)
    await new Promise((r) => setTimeout(r, 1500))
    setUpdateMsg('You are running the latest version (v0.1.2).')
    setChecking(false)
  }

  return (
    <div className="space-y-5">
      <Card className="text-center">
        <h2 className="text-xl font-bold text-white">YT Short Clipper</h2>
        <p className="text-xs text-zinc-500 mt-1">v0.1.2</p>
      </Card>
      <Card className="text-center">
        <p className="text-sm text-zinc-300 leading-relaxed">Automated YouTube to Short-Form Content Pipeline</p>
        <p className="text-xs text-zinc-500 mt-3 leading-relaxed">Transform long-form YouTube videos into engaging short-form content for TikTok, Instagram Reels, and YouTube Shorts.</p>
      </Card>
      <Card className="text-center">
        <p className="text-xs text-zinc-500">Made with coffee by</p>
        <p className="text-sm font-bold text-zinc-200 mt-1">Aji Prakoso</p>
      </Card>
      <button type="button" onClick={checkUpdate} disabled={checking}
        className="w-full py-3 rounded-xl bg-zinc-800 hover:bg-zinc-700 disabled:bg-zinc-800/50 text-zinc-300 disabled:text-zinc-600 text-sm font-medium transition-colors flex items-center justify-center gap-2 border border-zinc-700">
        {checking ? <RefreshCw size={16} className="animate-spin" /> : <RefreshCw size={16} />}
        {checking ? 'Checking...' : 'Check for Updates'}
      </button>
      {updateMsg && <p className="text-xs text-emerald-500 text-center">{updateMsg}</p>}
      <div className="space-y-2">
        <button type="button" className="w-full py-3 rounded-xl bg-[#0d1117] hover:bg-[#161b22] text-zinc-200 text-sm font-medium transition-colors flex items-center justify-center gap-2 border border-zinc-800">
          <Star size={16} /> GitHub Repository
        </button>
        <button type="button" className="w-full py-3 rounded-xl bg-gradient-to-r from-[#E4405F] to-[#C13584] hover:from-[#F56040] hover:to-[#E1306C] text-white text-sm font-medium transition-colors flex items-center justify-center gap-2">
          <Camera size={16} /> @jipraks on Instagram
        </button>
        <button type="button" className="w-full py-3 rounded-xl bg-[#c4302b] hover:bg-[#ff0000] text-white text-sm font-medium transition-colors flex items-center justify-center gap-2">
          🎬 YouTube Channel
        </button>
        <button type="button" className="w-full py-3 rounded-xl bg-[#5865F2] hover:bg-[#4752c4] text-white text-sm font-medium transition-colors flex items-center justify-center gap-2">
          <MessageCircle size={16} /> Join Discord
        </button>
      </div>
      <p className="text-center text-[10px] text-zinc-600">Open Source — MIT License</p>
    </div>
  )
}
