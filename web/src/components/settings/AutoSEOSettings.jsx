import { useState, useEffect } from 'react'
import { CheckCircle, LoaderCircle } from 'lucide-react'
import { Card } from './shared'

export default function AutoSEOSettings({ onSave, saving, initialData }) {
  const [enabled, setEnabled] = useState(false)
  const [autoTitle, setAutoTitle] = useState(true)
  const [autoDesc, setAutoDesc] = useState(true)
  const [autoTags, setAutoTags] = useState(true)

  useEffect(() => {
    if (!initialData) return
    if (initialData.enabled !== undefined) setEnabled(initialData.enabled)
    if (initialData.auto_title !== undefined) setAutoTitle(initialData.auto_title)
    if (initialData.auto_description !== undefined) setAutoDesc(initialData.auto_description)
    if (initialData.auto_tags !== undefined) setAutoTags(initialData.auto_tags)
  }, [initialData])

  return (
    <div className="space-y-5">
      <Card>
        <h3 className="text-sm font-bold text-zinc-200 mb-3">Auto-SEO</h3>
        <label className="flex items-center gap-2 text-xs text-zinc-300 mb-4 cursor-pointer">
          <input type="checkbox" checked={enabled} onChange={() => setEnabled(!enabled)} className="accent-indigo-500" />
          Auto-generate SEO metadata on completion
        </label>
        <div className={`space-y-3 ${enabled ? '' : 'opacity-40 pointer-events-none'}`}>
          {[{ label: 'Auto Title', key: 'auto_title', val: autoTitle, set: setAutoTitle },
            { label: 'Auto Description', key: 'auto_description', val: autoDesc, set: setAutoDesc },
            { label: 'Auto Tags', key: 'auto_tags', val: autoTags, set: setAutoTags }].map((item) => (
            <label key={item.key} className="flex items-center gap-2 text-xs text-zinc-300 cursor-pointer">
              <input type="checkbox" checked={item.val} onChange={() => item.set(!item.val)} className="accent-indigo-500" />
              {item.label}
            </label>
          ))}
        </div>
      </Card>
      <button onClick={() => onSave({ enabled, auto_title: autoTitle, auto_description: autoDesc, auto_tags: autoTags })} disabled={saving}
        className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold flex items-center justify-center gap-2">
        {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
        {saving ? 'Saving...' : 'Save Auto-SEO Settings'}
      </button>
    </div>
  )
}
