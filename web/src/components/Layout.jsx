import { Outlet, useNavigate, useLocation } from 'react-router-dom'
import { Clapperboard, Settings, Cpu, FolderOpen, Wrench, Sparkles } from 'lucide-react'

const FOOTER_LINKS = [
  { label: 'GitHub', href: '#github' },
  { label: 'API Key', href: '#api-key' },
  { label: 'Status', href: '#', onClick: true },
]

export default function Layout() {
  const navigate = useNavigate()
  const location = useLocation()

  const nav = [
    { label: 'Analyze', icon: Sparkles, path: '/dashboard/analyze', active: location.pathname.startsWith('/dashboard/analyze') },
    { label: 'Library', icon: FolderOpen, path: '/dashboard/library', active: location.pathname.startsWith('/dashboard/library') },
    { label: 'Settings', icon: Settings, path: '/settings', active: location.pathname.startsWith('/settings') },
    { label: 'Status', icon: Cpu, path: '/settings/status', active: location.pathname === '/settings/status' },
    { label: 'Tools', icon: Wrench, path: '/settings/tools', active: location.pathname === '/settings/tools' },
  ]

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      {/* ── Navbar ── */}
      <header className="sticky top-0 z-30 bg-zinc-950/80 backdrop-blur-md border-b border-zinc-800/60">
        <div className="max-w-7xl mx-auto flex items-center justify-between px-6 h-14">
          <button onClick={() => navigate('/')}
            className="flex items-center gap-2.5 group">
            <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 shadow-lg shadow-indigo-500/20 group-hover:shadow-indigo-500/30 transition-shadow">
              <Clapperboard size={16} className="text-white" />
            </div>
            <span className="text-sm font-bold text-white hidden sm:block">YT Short Clipper</span>
          </button>
          <nav className="flex items-center gap-1">
            {nav.map(item => (
              <button key={item.label} onClick={() => navigate(item.path)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                  item.active
                    ? 'bg-zinc-800 text-white'
                    : 'text-zinc-400 hover:text-white hover:bg-zinc-800/50'
                }`}>
                {item.label}
              </button>
            ))}
          </nav>
        </div>
      </header>

      {/* ── Page content ── */}
      <main className="flex-1 flex flex-col">
        <Outlet />
      </main>

      {/* ── Footer ── */}
      <footer className="border-t border-zinc-800/50 px-6 py-3">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <p className="text-[11px] text-zinc-600">© 2026 YT Short Clipper</p>
          <div className="flex items-center gap-4">
            {FOOTER_LINKS.map(link => (
              <button key={link.label} onClick={() => {
                if (link.onClick) navigate('/settings/status')
                else window.open(link.href, '_blank')
              }}
                className="text-[11px] text-zinc-600 hover:text-zinc-400 transition-colors">
                {link.label}
              </button>
            ))}
          </div>
        </div>
      </footer>
    </div>
  )
}
