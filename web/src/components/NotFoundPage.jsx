import { useNavigate } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'

export default function NotFoundPage() {
  const navigate = useNavigate()
  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col items-center justify-center gap-5 px-4"
      style={{ background: 'radial-gradient(ellipse at center, #18181b 0%, #000 100%)' }}>
      <div className="text-center">
        <p className="text-5xl font-bold text-zinc-800 mb-2">404</p>
        <h1 className="text-lg font-semibold text-white mb-1">Page Not Found</h1>
        <p className="text-sm text-zinc-500">This route doesn't exist.</p>
      </div>
      <button onClick={() => navigate('/')}
        className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-white/5 border border-white/10 hover:bg-white/10 text-sm text-zinc-300 transition-all">
        <ArrowLeft size={15} /> Back to Dashboard
      </button>
    </div>
  )
}
