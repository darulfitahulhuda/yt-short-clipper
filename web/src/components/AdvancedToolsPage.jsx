import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Wrench } from 'lucide-react'

export default function AdvancedToolsPage() {
  const navigate = useNavigate()

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col items-center justify-center">
      <div className="flex items-center gap-3 mb-4 text-zinc-400">
        <Wrench size={36} />
      </div>
      <h1 className="text-2xl font-bold text-white mb-2">Advanced Tools</h1>
      <p className="text-zinc-500 text-sm mb-6">Batch processing & utilities — coming soon</p>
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
