import { Sparkles, ExternalLink } from 'lucide-react'

export default function AutoKlipPromoModal({ isOpen, onClose }) {
  if (!isOpen) return null

  function handleTry() {
    window.open('https://dub.sh/autoklip', '_blank')
    onClose?.()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={onClose}>
      <div className="bg-zinc-900 border border-zinc-700 rounded-2xl shadow-2xl w-full max-w-sm mx-4" onClick={(e) => e.stopPropagation()}>
        <div className="p-6 text-center space-y-4">
          <div className="text-4xl">✨</div>
          <h2 className="text-lg font-bold text-white">Mau Bikin Klip Lebih Praktis?</h2>
          <p className="text-sm text-zinc-400">Coba AutoKlip — iOS, Android, dan Web.</p>
          <div className="bg-zinc-800 rounded-xl p-4 text-xs text-zinc-300 text-left space-y-1">
            <p>🚀 Buat short dari YouTube langsung dari HP</p>
            <p>☁️ Semua processing di cloud — gak perlu GPU</p>
            <p>📱 Auto-upload ke TikTok, Reels, Shorts</p>
          </div>
        </div>
        <div className="flex gap-3 p-5 border-t border-zinc-800">
          <button type="button" onClick={onClose} className="flex-1 py-2.5 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs font-medium">Nanti Saja</button>
          <button type="button" onClick={handleTry} className="flex-1 py-2.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 text-white text-xs font-bold flex items-center justify-center gap-2">
            <ExternalLink size={14} /> Coba AutoKlip
          </button>
        </div>
      </div>
    </div>
  )
}
