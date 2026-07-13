import { useState } from 'react'
import { X, Shield } from 'lucide-react'

export default function TermsOfServiceModal({ isOpen, onAccept }) {
  const [agreed, setAgreed] = useState(false)

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
      <div className="bg-zinc-900 border border-zinc-700 rounded-2xl shadow-2xl w-full max-w-lg mx-4 max-h-[85vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between p-5 border-b border-zinc-800">
          <div className="flex items-center gap-2"><Shield size={18} className="text-indigo-400" /><h2 className="text-base font-bold text-white">Terms of Service</h2></div>
        </div>
        <div className="flex-1 overflow-y-auto p-5 text-xs text-zinc-400 leading-relaxed space-y-3">
          <p>By using YT Short Clipper, you agree to the following terms:</p>
          <p>1. You are responsible for any content you create and distribute using this tool.</p>
          <p>2. You must comply with YouTube, TikTok, Instagram, and Facebook's terms of service when uploading content.</p>
          <p>3. This tool is provided "as is" without warranty of any kind.</p>
          <p>4. You may not use this tool for spam, harassment, or any illegal activity.</p>
          <p>5. The developers are not responsible for any copyright claims, strikes, or bans resulting from the use of this tool.</p>
          <p>6. API keys are stored locally and are never sent to third parties.</p>
          <p className="text-zinc-500 mt-4">Last updated: July 2026</p>
        </div>
        <div className="p-5 border-t border-zinc-800 space-y-3">
          <label className="flex items-center gap-2 text-xs text-zinc-300 cursor-pointer">
            <input type="checkbox" checked={agreed} onChange={() => setAgreed(!agreed)} className="accent-indigo-500" />
            I have read and agree to the Terms of Service
          </label>
          <button type="button" onClick={() => agreed && onAccept?.()} disabled={!agreed}
            className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:bg-zinc-700 text-white text-xs font-bold transition-colors">
            Accept & Continue
          </button>
        </div>
      </div>
    </div>
  )
}
