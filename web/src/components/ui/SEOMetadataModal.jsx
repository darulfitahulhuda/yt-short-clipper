import { useState, useEffect } from 'react'
import { X, Copy, RefreshCw, CheckCircle2, LoaderCircle, TrendingUp } from 'lucide-react'

export default function SEOMetadataModal({
  isOpen, onClose, clip, onSEOGenerate, existingSEO,
  onTrendingTags, onSave, platform = 'youtube', onPlatformChange,
}) {
  const [title, setTitle] = useState('')
  const [desc, setDesc] = useState('')
  const [tags, setTags] = useState('')
  const [generating, setGenerating] = useState(false)
  const [trendingLoading, setTrendingLoading] = useState(false)
  const [copied, setCopied] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (isOpen && existingSEO) {
      setTitle(existingSEO.title || '')
      setDesc(existingSEO.description || '')
      const t = existingSEO.tags
      setTags(Array.isArray(t) ? t.join(', ') : (typeof t === 'string' ? t : ''))
    }
  }, [isOpen, existingSEO])

  if (!isOpen) return null

  async function handleRegenerate() {
    if (!onSEOGenerate) return
    setGenerating(true)
    try {
      const seo = await onSEOGenerate()
      if (seo) {
        setTitle(seo.title || '')
        setDesc(seo.description || '')
        setTags((seo.tags || []).join(', '))
      }
    } finally {
      setGenerating(false)
    }
  }

  function handleCopy() {
    const text = `Title: ${title}\n\nDescription: ${desc}\n\nTags: ${tags}`
    navigator.clipboard?.writeText(text).then(() => { setCopied(true); setTimeout(() => setCopied(false), 2000) })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={onClose}>
      <div className="bg-zinc-900 border border-zinc-700 rounded-2xl shadow-2xl w-full max-w-lg mx-4 max-h-[85vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between p-5 border-b border-zinc-800">
          <h2 className="text-base font-bold text-white">📝 SEO Metadata</h2>
          <button type="button" onClick={onClose} className="p-1 rounded-lg text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800"><X size={18} /></button>
        </div>
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {/* Platform selector */}
          {onPlatformChange && (
            <div className="flex gap-2">
              {['youtube', 'facebook'].map(p => (
                <button type="button" key={p} onClick={() => onPlatformChange(p)}
                  className={`flex-1 py-1.5 rounded-lg text-[10px] font-semibold transition-all ${
                    platform === p ? 'bg-indigo-600 text-white' : 'bg-zinc-800 text-zinc-400 hover:text-zinc-200'
                  }`}>
                  {p === 'youtube' ? '▶ YouTube' : '📘 Facebook'}
                </button>
              ))}
            </div>
          )}
          <div>
            <div className="flex items-center justify-between mb-1"><label className="text-xs font-bold text-zinc-300">Title</label><span className="text-[10px] text-zinc-500">{(title||'').length}/100</span></div>
            <input type="text" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={100} className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
          </div>
          <div>
            <div className="flex items-center justify-between mb-1"><label className="text-xs font-bold text-zinc-300">Description</label><span className="text-[10px] text-zinc-500">{(desc||'').length}/5000</span></div>
            <textarea value={desc} onChange={(e) => setDesc(e.target.value)} maxLength={5000} rows={4} className="w-full px-3 py-2 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-y" />
          </div>
          <div>
            <div className="flex items-center justify-between mb-1"><label className="text-xs font-bold text-zinc-300">Tags (comma-separated)</label><span className="text-[10px] text-zinc-500">{(tags||'').split(',').filter(Boolean).length} tags</span></div>
            <textarea value={tags} onChange={(e) => setTags(e.target.value)} rows={3} className="w-full px-3 py-2 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-y" />
          </div>
        </div>
        <div className="flex gap-3 p-5 border-t border-zinc-800 flex-wrap">
          <button type="button" onClick={handleRegenerate} disabled={generating} className="flex-1 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2 min-w-[90px]">
            {generating ? <LoaderCircle size={14} className="animate-spin" /> : <RefreshCw size={14} />}
            {generating ? 'Generating...' : 'Regenerate'}
          </button>
          {onTrendingTags && (
            <button type="button" onClick={async () => {
              setTrendingLoading(true)
              try {
                const researched = await onTrendingTags()
                if (researched?.length) {
                  setTags(prev => {
                    const existing = prev.split(',').map(t => t.trim()).filter(Boolean)
                    const merged = [...new Set([...existing, ...researched])]
                    return merged.join(', ')
                  })
                }
              } finally { setTrendingLoading(false) }
            }} disabled={trendingLoading || generating}
              className="flex-1 py-2.5 rounded-xl bg-purple-600 hover:bg-purple-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2 min-w-[90px]">
              {trendingLoading ? <LoaderCircle size={14} className="animate-spin" /> : <TrendingUp size={14} />}
              {trendingLoading ? 'Researching...' : 'Trending'}
            </button>
          )}
          <button type="button" onClick={handleCopy} className="flex-1 py-2.5 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs font-bold flex items-center justify-center gap-2 min-w-[90px]">
            {copied ? <CheckCircle2 size={14} className="text-emerald-500" /> : <Copy size={14} />}
            {copied ? 'Copied!' : 'Copy All'}
          </button>
          {onSave && (
            <button type="button" onClick={async () => {
              setSaving(true)
              try {
                await onSave({ title, description: desc, tags })
              } finally { setSaving(false) }
            }} disabled={saving}
              className="flex-1 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2 min-w-[90px]">
              {saving ? <LoaderCircle size={14} className="animate-spin" /> : '💾'}
              {saving ? 'Saving...' : 'Save to Clip'}
            </button>
          )}
          <button type="button" onClick={onClose} className="flex-1 py-2.5 rounded-xl bg-zinc-700 hover:bg-zinc-600 text-zinc-300 text-xs font-bold min-w-[90px]">Done</button>
        </div>
      </div>
    </div>
  )
}
