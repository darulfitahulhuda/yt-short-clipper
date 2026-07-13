import { useState, useRef, useEffect } from 'react'
import { ChevronDown, X } from 'lucide-react'

export default function SearchableModelDropdown({ models, value, onChange, placeholder }) {
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')
  const ref = useRef(null)

  useEffect(() => {
    const handler = (e) => { if (!ref.current?.contains(e.target)) setOpen(false) }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  const filtered = models.filter((m) => m.toLowerCase().includes(search.toLowerCase()))
  const displayValue = value || placeholder || 'Select model...'

  return (
    <div ref={ref} className="relative">
      <button type="button" onClick={() => setOpen(!open)}
        className="w-full h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-left flex items-center justify-between text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500">
        <span className={value ? '' : 'text-zinc-500'}>{displayValue}</span>
        <ChevronDown size={14} className={`text-zinc-500 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      {open && (
        <div className="absolute top-full left-0 right-0 mt-1 z-50 bg-zinc-800 border border-zinc-700 rounded-xl shadow-xl overflow-hidden">
          <div className="p-2 border-b border-zinc-700">
            <input type="text" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search models..."
              className="w-full h-8 px-2.5 rounded-lg bg-zinc-900 border border-zinc-700 text-xs text-zinc-200 placeholder-zinc-500 focus:outline-none focus:ring-1 focus:ring-indigo-500" />
          </div>
          <div className="max-h-48 overflow-y-auto">
            {filtered.length === 0 ? (
              <p className="text-xs text-zinc-500 text-center py-4">No models found</p>
            ) : (
              filtered.map((m) => (
                <button key={m} type="button" onClick={() => { onChange(m); setOpen(false); setSearch('') }}
                  className={`w-full text-left px-3 py-2 text-xs transition-colors ${m === value ? 'bg-indigo-600/20 text-indigo-400' : 'text-zinc-300 hover:bg-zinc-700'}`}>
                  {m}
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  )
}
