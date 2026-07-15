import { useState, useEffect } from 'react'
import { CheckCircle, LoaderCircle } from 'lucide-react'
import { Card } from './shared'

export default function AutoSEOSettings({ onSave, saving, initialData }) {
  const [enabled, setEnabled] = useState(false)
  const [researchTrending, setResearchTrending] = useState(true)
  const [platform, setPlatform] = useState('youtube')
  const [maxTags, setMaxTags] = useState(12)

  useEffect(() => {
    if (!initialData) return
    if (initialData.enabled !== undefined) setEnabled(initialData.enabled)
    if (initialData.research_trending_tags !== undefined) setResearchTrending(initialData.research_trending_tags)
    if (initialData.platform) setPlatform(initialData.platform)
    if (initialData.max_tags) setMaxTags(initialData.max_tags)
  }, [initialData])

  return (
    <div className="space-y-5">
      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-3">Auto-SEO</h3>
        <p className="text-xs text-zinc-500 mb-4">
          Auto-generate SEO title, description, and trending tags after each clip finishes processing.
          Matches the desktop auto-SEO pipeline (LLM + HashtagResearcher).
        </p>

        <label className="flex items-center gap-2 text-xs text-zinc-300 mb-4 cursor-pointer">
          <input type="checkbox" checked={enabled} onChange={() => setEnabled(!enabled)} className="accent-indigo-500" />
          Enable Auto-SEO after processing
        </label>

        <div className={`space-y-4 ${enabled ? '' : 'opacity-40 pointer-events-none'}`}>
          {/* Platform */}
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1.5">Default Platform</label>
            <div className="flex gap-2">
              {['youtube', 'facebook'].map(p => (
                <button type="button" key={p} onClick={() => setPlatform(p)}
                  className={`flex-1 py-2 rounded-lg text-xs font-semibold border transition-all ${
                    platform === p
                      ? 'bg-indigo-600/20 border-indigo-500 text-indigo-300'
                      : 'border-zinc-800 text-zinc-500 hover:border-zinc-700'
                  }`}>
                  {p === 'youtube' ? '▶ YouTube' : '📘 Facebook'}
                </button>
              ))}
            </div>
          </div>

          {/* Research trending tags */}
          <label className="flex items-center gap-2 text-xs text-zinc-300 cursor-pointer">
            <input type="checkbox" checked={researchTrending} onChange={() => setResearchTrending(!researchTrending)}
              className="accent-indigo-500" />
            Research trending tags (AI + niche detection)
          </label>

          {/* Max tags */}
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Max Tags: {maxTags}</label>
            <input type="range" min="5" max="30" step="1" value={maxTags}
              onChange={(e) => setMaxTags(parseInt(e.target.value))}
              className="w-full h-1.5 accent-indigo-500" />
            <div className="flex justify-between text-[9px] text-zinc-600 mt-0.5">
              <span>5</span><span>15</span><span>30</span>
            </div>
          </div>
        </div>
      </Card>

      <button type="button"
        onClick={() => onSave({
          enabled,
          research_trending_tags: researchTrending,
          platform,
          max_tags: maxTags,
        })}
        disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Auto-SEO Settings'}
      </button>
    </div>
  )
}
