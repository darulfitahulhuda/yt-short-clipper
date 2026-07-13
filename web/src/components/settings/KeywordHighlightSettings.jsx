import { useState, useEffect } from 'react'
import { CheckCircle, LoaderCircle, Plus, X } from 'lucide-react'
import { Card } from './shared'

export default function KeywordHighlightSettings({ onSave, saving, initialData }) {
  const [enabled, setEnabled] = useState(false)
  const [keywords, setKeywords] = useState([])
  const [input, setInput] = useState('')
  const [color, setColor] = useState('#fbbf24')

  useEffect(() => {
    if (!initialData) return
    if (initialData.enabled !== undefined) setEnabled(initialData.enabled)
    if (initialData.keywords) setKeywords(initialData.keywords)
  }, [initialData])

  function addKeyword() {
    if (!input.trim()) return
    setKeywords((prev) => [...prev, { word: input.trim(), color }])
    setInput('')
  }

  function removeKeyword(i) { setKeywords((prev) => prev.filter((_, j) => j !== i)) }

  return (
    <div className="space-y-5">
      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-3">Keyword Highlight</h3>
        <label className="flex items-center gap-2 text-xs text-zinc-300 mb-4 cursor-pointer">
          <input type="checkbox" checked={enabled} onChange={() => setEnabled(!enabled)} className="accent-indigo-500" />
          Enable keyword highlighting in captions
        </label>
        <div className={`space-y-3 ${enabled ? '' : 'opacity-40 pointer-events-none'}`}>
          <div className="flex gap-2">
            <input type="text" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Add keyword..."
              className="flex-1 h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
            <input type="color" value={color} onChange={(e) => setColor(e.target.value)} className="w-9 h-9 rounded-lg border border-zinc-700 bg-transparent cursor-pointer" />
            <button type="button" onClick={addKeyword} className="px-3 h-9 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium flex items-center gap-1"><Plus size={14} /> Add</button>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {keywords.map((kw, i) => (
              <span key={i} className="flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-medium border" style={{ borderColor: kw.color, color: kw.color, background: `${kw.color}20` }}>
                {kw.word}
                <button onClick={() => removeKeyword(i)} className="hover:opacity-60"><X size={12} /></button>
              </span>
            ))}
            {keywords.length === 0 && <p className="text-[11px] text-zinc-600">No keywords added yet</p>}
          </div>
        </div>
      </Card>
      <button onClick={() => onSave({ enabled, keywords })} disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Keyword Highlight Settings'}
      </button>
    </div>
  )
}
