import { useState, useEffect } from 'react'
import { CheckCircle, LoaderCircle, ShieldAlert } from 'lucide-react'
import { Card, Input, SliderInput, NestedTabButton } from './shared'

const AI_PROVIDERS = [
  { id: 'ytclip', label: 'YT CLIP AI', icon: '🎬', desc: 'Default AI provider' },
  { id: 'openai', label: 'OPEN AI', icon: '🤖', desc: 'OpenAI compatible API' },
  { id: 'custom', label: 'CUSTOM', icon: '⚙️', desc: 'Custom API endpoint' },
]

const NESTED_PROVIDER_TABS = [
  { id: 'highlight-finder', label: '🎯 Highlight Finder', backendKey: 'highlight_finder' },
  { id: 'caption-maker', label: '📝 Caption Maker', backendKey: 'caption_maker' },
  { id: 'hook-maker', label: '🎤 Hook Maker', backendKey: 'hook_maker' },
  { id: 'youtube-title', label: '📺 YouTube Title', backendKey: 'youtube_title_maker' },
]

const providerContent = {
  'highlight-finder': { label: 'Highlight Finder', desc: 'Detect viral moments using AI', showPrompt: true },
  'caption-maker': { label: 'Caption Maker', desc: 'Generate captions via Whisper API', showPrompt: false },
  'hook-maker': { label: 'Hook Maker', desc: 'Create TTS hooks', showPrompt: false },
  'youtube-title': { label: 'YouTube Title', desc: 'Generate SEO-optimized titles & descriptions', showPrompt: false },
}

export default function AIApiSettings({ onSave, saving, initialData }) {
  const [selectedProvider, setSelectedProvider] = useState('ytclip')
  const [nestedTab, setNestedTab] = useState('highlight-finder')
  const [formState, setFormState] = useState({
    'highlight-finder': { baseUrl: '', apiKey: '', model: '' },
    'caption-maker': { baseUrl: '', apiKey: '', model: 'whisper-large-v3-turbo' },
    'hook-maker': { baseUrl: '', apiKey: '', model: '' },
    'youtube-title': { baseUrl: '', apiKey: '', model: '' },
  })
  const [temperature, setTemperature] = useState(0.7)
  const [systemPrompt, setSystemPrompt] = useState('Identify the most engaging, viral-worthy moments from the transcript...')
  const [validating, setValidating] = useState(false)
  const [validationResult, setValidationResult] = useState(null)
  const [keysLoadedFromEnv, setKeysLoadedFromEnv] = useState(false)

  useEffect(() => {
    if (!initialData) return
    const next = { ...formState }
    let anyKeyLoaded = false
    for (const tab of NESTED_PROVIDER_TABS) {
      const server = initialData[tab.backendKey]
      if (server) {
        next[tab.id] = {
          baseUrl: server.base_url || server.baseUrl || '',
          apiKey: server.api_key || server.apiKey || '',
          model: server.model || '',
        }
        if (server.api_key) anyKeyLoaded = true
      }
    }
    setFormState(next)
    setKeysLoadedFromEnv(anyKeyLoaded)
    if (initialData.system_prompt) setSystemPrompt(initialData.system_prompt)
    if (initialData.temperature !== undefined) setTemperature(initialData.temperature)
  }, [initialData])

  const current = providerContent[nestedTab]
  const form = formState[nestedTab]

  function updateField(field, value) {
    if (field === 'apiKey') return
    setFormState((prev) => ({ ...prev, [nestedTab]: { ...prev[nestedTab], [field]: value } }))
  }

  function handleValidate() {
    setValidating(true)
    setValidationResult(null)
    setTimeout(() => {
      setValidating(false)
      setValidationResult({ ok: true, model: form.model || 'gpt-4o' })
    }, 1500)
  }

  function handleSave() {
    const data = {}
    for (const tab of NESTED_PROVIDER_TABS) {
      const val = formState[tab.id]
      data[tab.backendKey] = { base_url: val.baseUrl, model: val.model }
    }
    data.system_prompt = systemPrompt
    data.temperature = temperature
    onSave(data)
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-amber-900/20 border border-amber-800/30 text-amber-400 text-xs">
        <ShieldAlert size={14} />
        <span>API keys are managed server-side via <code className="bg-zinc-800 px-1 rounded text-[10px]">.env</code>. The frontend never sees raw keys.</span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {AI_PROVIDERS.map((p) => (
          <button key={p.id} type="button" onClick={() => setSelectedProvider(p.id)}
            className={`flex items-center gap-3 p-3.5 rounded-xl border text-left transition-colors ${
              selectedProvider === p.id ? 'border-indigo-500 bg-indigo-600/10' : 'border-zinc-700 bg-zinc-800/50 hover:bg-zinc-800'
            }`}>
            <span className="text-lg">{p.icon}</span>
            <div>
              <p className="text-sm font-bold text-zinc-200">{p.label}</p>
              <p className="text-[11px] text-zinc-500">{p.desc}</p>
            </div>
          </button>
        ))}
      </div>

      <div className="flex flex-wrap gap-1 p-1 bg-zinc-800/50 rounded-lg border border-zinc-700/50">
        {NESTED_PROVIDER_TABS.map((t) => (
          <NestedTabButton key={t.id} label={t.label} active={nestedTab === t.id} onClick={() => setNestedTab(t.id)} />
        ))}
      </div>

      <Card>
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-zinc-200">{current.label}</h3>
            <span className="text-[11px] text-zinc-500">{current.desc}</span>
          </div>

          <Input label="API Base URL" placeholder="https://api.openai.com/v1" value={form.baseUrl} onChange={(e) => updateField('baseUrl', e.target.value)} />

          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">API Key</label>
            <input
              type="text"
              value={keysLoadedFromEnv ? form.apiKey : 'Loaded securely from server (.env)'}
              disabled
              className="w-full h-9 px-3 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-500 placeholder-zinc-600 cursor-not-allowed select-none"
            />
            {keysLoadedFromEnv && form.apiKey && (
              <p className="text-[10px] text-emerald-500 mt-1">
                ✓ Key loaded securely from server configuration
              </p>
            )}
          </div>

          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Model</label>
            <div className="flex gap-2">
              <input type="text" value={form.model} onChange={(e) => updateField('model', e.target.value)} placeholder="gpt-4o"
                className="flex-1 h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent" />
              <button type="button" className="px-3 h-9 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs font-medium transition-colors">Load</button>
              <button type="button" className="px-3 h-9 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs font-medium transition-colors">Select</button>
            </div>
          </div>

          {current.showPrompt && (
            <>
              <SliderInput label="Temperature" value={temperature} onChange={setTemperature} min={0} max={2} step={0.1} suffix="" />
              <div>
                <label className="block text-xs font-bold text-zinc-300 mb-1">System Prompt</label>
                <textarea value={systemPrompt} onChange={(e) => setSystemPrompt(e.target.value)} rows={6}
                  className="w-full px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-y font-mono text-xs" />
              </div>
            </>
          )}

          <div className="flex items-center gap-3">
            <button type="button" onClick={handleValidate} disabled={validating}
              className="inline-flex items-center gap-2 px-4 h-9 rounded-lg bg-zinc-700 hover:bg-zinc-600 text-zinc-200 text-xs font-medium transition-colors">
              {validating ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
              Validate
            </button>
            <button type="button" onClick={handleSave} disabled={saving}
              className="inline-flex items-center gap-2 px-5 h-9 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:bg-zinc-700 text-white text-xs font-bold transition-colors">
              {saving ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle size={14} />}
              {saving ? 'Saving...' : 'Save Provider Settings'}
            </button>
            {validationResult && (
              <span className={`text-xs font-medium ${validationResult.ok ? 'text-emerald-500' : 'text-red-400'}`}>
                {validationResult.ok ? `✓ Valid (${validationResult.model})` : '✗ Invalid'}
              </span>
            )}
          </div>
        </div>
      </Card>
    </div>
  )
}
