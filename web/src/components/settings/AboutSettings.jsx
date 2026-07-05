import { Star, Camera } from 'lucide-react'
import { Card } from './shared'

export default function AboutSettings() {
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
      </div>

      <p className="text-center text-[10px] text-zinc-600">Open Source — MIT License</p>
    </div>
  )
}
