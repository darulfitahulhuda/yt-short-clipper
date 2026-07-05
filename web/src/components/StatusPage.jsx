import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Cpu } from 'lucide-react'

export default function StatusPage() {
  const navigate = useNavigate()

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col items-center justify-center">
      <div className="flex items-center gap-3 mb-4 text-amber-400">
        <Cpu size={36} />
      </div>
      <h1 className="text-2xl font-bold text-white mb-2">API & Library Status</h1>
      <p className="text-zinc-500 text-sm mb-6">Dependency health check — coming soon</p>
      <button
        type="button"
        onClick={() => navigate('/')}
        className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white text-sm font-medium transition-colors"
      >
        <ArrowLeft size={16} />
        Go Back to Home
      </button>
    </div>
  )
}
