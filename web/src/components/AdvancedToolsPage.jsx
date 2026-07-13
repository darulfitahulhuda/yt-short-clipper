import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowLeft, Layers, Image, Music, Film, Hash, LoaderCircle,
  Plus, X, CheckCircle2, XCircle,
} from 'lucide-react'
import api from '../services/api'

const TABS = [
  { id: 'batch', label: 'Batch Process', icon: Layers },
  { id: 'broll', label: 'B-Roll Inject', icon: Image },
  { id: 'music', label: 'Music Mix', icon: Music },
  { id: 'compose', label: 'Compose', icon: Film },
  { id: 'hashtag', label: 'Hashtag Research', icon: Hash },
]

function TabBtn({ tab, active, onClick }) {
  const Icon = tab.icon
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium whitespace-nowrap transition-colors ${
        active ? 'bg-indigo-600/20 text-indigo-400 border border-indigo-600/30' : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/50'
      }`}
    >
      <Icon size={14} />
      {tab.label}
    </button>
  )
}

function Input({ label, value, onChange, placeholder, type, rows }) {
  const C = rows ? 'textarea' : 'input'
  const cls = 'w-full px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent'
  return (
    <div>
      <label className="block text-xs font-bold text-zinc-300 mb-1">{label}</label>
      {C === 'textarea' ? (
        <textarea value={value} onChange={onChange} placeholder={placeholder} rows={rows} className={`${cls} py-2 resize-y`} />
      ) : (
        <input type={type || 'text'} value={value} onChange={onChange} placeholder={placeholder} className={`${cls} h-9`} />
      )}
    </div>
  )
}

function ResultBox({ result }) {
  if (!result) return null
  return (
    <div className={`mt-3 p-3 rounded-lg text-xs font-medium ${
      result.ok ? 'bg-emerald-900/30 text-emerald-400 border border-emerald-800/40' : 'bg-red-900/30 text-red-400 border border-red-800/40'
    }`}>
      {result.ok ? <CheckCircle2 size={14} className="inline mr-1" /> : <XCircle size={14} className="inline mr-1" />}
      {result.msg}
    </div>
  )
}

function Toast({ msg, type, onClose }) {
  if (!msg) return null
  const [visible, setVisible] = useState(true)
  setTimeout(() => { setVisible(false); onClose?.() }, 3000)
  if (!visible) return null
  return (
    <div className={`fixed top-4 right-4 z-50 flex items-center gap-2 px-4 py-3 rounded-xl shadow-lg text-sm font-medium ${
      type === 'success' ? 'bg-emerald-800 text-emerald-100 border border-emerald-700' : 'bg-red-800 text-red-100 border border-red-700'
    }`}>
      {type === 'success' ? <CheckCircle2 size={16} /> : <XCircle size={16} />}
      {msg}
    </div>
  )
}

/* ── Tool panels ── */

function BatchPanel() {
  const [urls, setUrls] = useState('')
  const [numClips, setNumClips] = useState(5)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  async function handleSubmit() {
    const list = urls.split('\n').map((u) => u.trim()).filter(Boolean)
    if (!list.length) { setResult({ ok: false, msg: 'Enter at least one URL' }); return }
    setLoading(true); setResult(null)
    try {
      const { data } = await api.batchProcess({
        urls: list.map((url) => ({ url, num_clips: numClips, add_captions: true, add_hook: true, subtitle_language: 'id' })),
      })
      setResult({ ok: true, msg: `Batch queued — batch_id: ${data.batch_id || data.task_id}` })
    } catch (e) {
      setResult({ ok: false, msg: e.response?.data?.detail || e.message })
    } finally { setLoading(false) }
  }

  return (
    <div className="space-y-4">
      <p className="text-xs text-zinc-400">Enter one YouTube URL per line. Each will be processed into multiple highlights.</p>
      <Input label="YouTube URLs (one per line)" value={urls} onChange={(e) => setUrls(e.target.value)} placeholder="https://youtube.com/watch?v=..." rows={5} />
      <Input label="Clips per video" value={numClips} onChange={(e) => setNumClips(Number(e.target.value))} type="number" />
      <button onClick={handleSubmit} disabled={loading} className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:bg-zinc-700 text-white text-xs font-bold transition-colors flex items-center justify-center gap-2">
        {loading && <LoaderCircle size={14} className="animate-spin" />}
        {loading ? 'Queuing...' : 'Start Batch Process'}
      </button>
      <ResultBox result={result} />
    </div>
  )
}

function BrollPanel() {
  const [videoPath, setVideoPath] = useState('')
  const [keywords, setKeywords] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  async function handleSubmit() {
    if (!videoPath.trim()) { setResult({ ok: false, msg: 'Video path required' }); return }
    setLoading(true); setResult(null)
    try {
      const kwPairs = keywords.split(',').map((k) => k.trim()).filter(Boolean).reduce((acc, k) => ({ ...acc, [k]: '🎯' }), {})
      const { data } = await api.injectBroll({
        main_video_path: videoPath.trim(),
        broll_video_path: '',
        keywords: kwPairs,
        max_inserts: 5,
        show_duration: 1.6,
      })
      setResult({ ok: true, msg: `B-roll injected → ${data.new_video_path || 'done'}` })
    } catch (e) {
      setResult({ ok: false, msg: e.response?.data?.detail || e.message })
    } finally { setLoading(false) }
  }

  return (
    <div className="space-y-4">
      <p className="text-xs text-zinc-400">Overlay keyword-based emoji / stock images onto your video (FFmpeg `drawtext`).</p>
      <Input label="Main Video Path" value={videoPath} onChange={(e) => setVideoPath(e.target.value)} placeholder="/path/to/video.mp4" />
      <Input label="Keywords (comma-separated)" value={keywords} onChange={(e) => setKeywords(e.target.value)} placeholder="olahraga, politik, viral" />
      <button onClick={handleSubmit} disabled={loading} className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:bg-zinc-700 text-white text-xs font-bold transition-colors flex items-center justify-center gap-2">
        {loading && <LoaderCircle size={14} className="animate-spin" />}
        {loading ? 'Injecting...' : 'Inject B-Roll'}
      </button>
      <ResultBox result={result} />
    </div>
  )
}

function MusicPanel() {
  const [videoPath, setVideoPath] = useState('')
  const [musicPath, setMusicPath] = useState('')
  const [bgVolume, setBgVolume] = useState(0.15)
  const [ducking, setDucking] = useState(true)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  async function handleSubmit() {
    if (!videoPath.trim() || !musicPath.trim()) { setResult({ ok: false, msg: 'Video and music paths required' }); return }
    setLoading(true); setResult(null)
    try {
      const { data } = await api.mixMusic({
        video_path: videoPath.trim(),
        music_path: musicPath.trim(),
        main_volume: 1.0,
        bg_volume: bgVolume,
        ducking,
      })
      setResult({ ok: true, msg: `Music mixed → ${data.new_video_path || 'done'}` })
    } catch (e) {
      setResult({ ok: false, msg: e.response?.data?.detail || e.message })
    } finally { setLoading(false) }
  }

  return (
    <div className="space-y-4">
      <p className="text-xs text-zinc-400">Mix background music with optional auto-ducking (side‑chain compression).</p>
      <Input label="Video Path" value={videoPath} onChange={(e) => setVideoPath(e.target.value)} placeholder="/path/to/video.mp4" />
      <Input label="Music File Path" value={musicPath} onChange={(e) => setMusicPath(e.target.value)} placeholder="/path/to/music.mp3" />
      <div>
        <label className="block text-xs font-bold text-zinc-300 mb-1.5">Background Volume: {(bgVolume * 100).toFixed(0)}%</label>
        <input type="range" min="0" max="0.5" step="0.01" value={bgVolume} onChange={(e) => setBgVolume(parseFloat(e.target.value))} className="w-full h-1.5 rounded-full appearance-none cursor-pointer bg-zinc-700 accent-indigo-500" />
      </div>
      <label className="flex items-center gap-2 text-xs text-zinc-300 cursor-pointer">
        <input type="checkbox" checked={ducking} onChange={() => setDucking(!ducking)} className="accent-indigo-500" />
        Enable auto-ducking (lower music when speech is detected)
      </label>
      <button onClick={handleSubmit} disabled={loading} className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:bg-zinc-700 text-white text-xs font-bold transition-colors flex items-center justify-center gap-2">
        {loading && <LoaderCircle size={14} className="animate-spin" />}
        {loading ? 'Mixing...' : 'Mix Music'}
      </button>
      <ResultBox result={result} />
    </div>
  )
}

function ComposePanel() {
  const [paths, setPaths] = useState([''])
  const [transition, setTransition] = useState('fade')
  const [title, setTitle] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  function updatePath(i, v) {
    const next = [...paths]; next[i] = v; setPaths(next)
  }
  function addPath() { setPaths([...paths, '']) }
  function removePath(i) { if (paths.length > 1) setPaths(paths.filter((_, j) => j !== i)) }

  async function handleSubmit() {
    const valid = paths.map((p) => p.trim()).filter(Boolean)
    if (valid.length < 2) { setResult({ ok: false, msg: 'Need at least 2 video paths' }); return }
    setLoading(true); setResult(null)
    try {
      const { data } = await api.composeClips({
        video_paths: valid,
        transition,
        transition_duration: 0.5,
        title_text: title,
      })
      setResult({ ok: true, msg: `Composed → ${data.new_video_path || 'done'}` })
    } catch (e) {
      setResult({ ok: false, msg: e.response?.data?.detail || e.message })
    } finally { setLoading(false) }
  }

  return (
    <div className="space-y-4">
      <p className="text-xs text-zinc-400">Merge multiple clips into a single video with optional transitions.</p>
      {paths.map((p, i) => (
        <div key={i} className="flex items-center gap-2">
          <div className="flex-1">
            <Input label={i === 0 ? 'Video Paths' : ''} value={p} onChange={(e) => updatePath(i, e.target.value)} placeholder={`/path/to/clip_${i + 1}.mp4`} />
          </div>
          {paths.length > 1 && (
            <button onClick={() => removePath(i)} className="mt-6 p-1.5 rounded-lg text-zinc-400 hover:text-red-400 hover:bg-zinc-800 transition-colors">
              <X size={14} />
            </button>
          )}
        </div>
      ))}
      <button onClick={addPath} className="flex items-center gap-1 text-xs text-indigo-400 hover:text-indigo-300 font-medium"><Plus size={14} /> Add Clip</button>
      <div>
        <label className="block text-xs font-bold text-zinc-300 mb-1">Transition</label>
        <select value={transition} onChange={(e) => setTransition(e.target.value)} className="w-full h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500">
          <option value="fade">Fade</option>
          <option value="hardcut">Hard Cut</option>
        </select>
      </div>
      <Input label="Title Card Text (optional)" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="My Compilation" />
      <button onClick={handleSubmit} disabled={loading} className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:bg-zinc-700 text-white text-xs font-bold transition-colors flex items-center justify-center gap-2">
        {loading && <LoaderCircle size={14} className="animate-spin" />}
        {loading ? 'Composing...' : 'Compose Clips'}
      </button>
      <ResultBox result={result} />
    </div>
  )
}

function HashtagPanel() {
  const [title, setTitle] = useState('')
  const [hook, setHook] = useState('')
  const [platform, setPlatform] = useState('youtube')
  const [loading, setLoading] = useState(false)
  const [tags, setTags] = useState(null)
  const [error, setError] = useState(null)

  async function handleSubmit() {
    if (!title.trim() && !hook.trim()) { setError('Enter a topic or hook text'); return }
    setLoading(true); setTags(null); setError(null)
    try {
      const { data } = await api.researchHashtags({
        clip_title: title.trim() || hook.trim(),
        hook_text: hook.trim(),
        transcript_text: '',
        platform,
        max_tags: 15,
      })
      setTags(data.hashtags || [])
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally { setLoading(false) }
  }

  return (
    <div className="space-y-4">
      <p className="text-xs text-zinc-400">AI-powered hashtag suggestions for your clip topic. Enter a title or hook text.</p>
      <Input label="Clip Title / Topic" value={title} onChange={(e) => setTitle(e.target.value)} placeholder='e.g., IHSG, MSIN, BUVA, BRPT' />
      <Input label="Hook Text (optional)" value={hook} onChange={(e) => setHook(e.target.value)} placeholder='e.g., "Market is crashing today..."' />
      <div>
        <label className="block text-xs font-bold text-zinc-300 mb-1">Platform</label>
        <select value={platform} onChange={(e) => setPlatform(e.target.value)} className="w-full h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500">
          <option value="youtube">YouTube</option>
          <option value="tiktok">TikTok</option>
          <option value="instagram">Instagram</option>
        </select>
      </div>
      <button onClick={handleSubmit} disabled={loading} className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:bg-zinc-700 text-white text-xs font-bold transition-colors flex items-center justify-center gap-2">
        {loading && <LoaderCircle size={14} className="animate-spin" />}
        {loading ? 'Researching...' : 'Research Hashtags'}
      </button>
      {error && <ResultBox result={{ ok: false, msg: error }} />}
      {tags && tags.length > 0 && (
        <div className="bg-zinc-900 rounded-xl border border-zinc-800 p-4">
          <p className="text-xs font-bold text-zinc-300 mb-2">{tags.length} Hashtags Found</p>
          <div className="flex flex-wrap gap-1.5">
            {tags.map((t, i) => (
              <span key={i} className="px-2 py-1 rounded-md bg-indigo-600/20 text-indigo-300 text-[11px] font-medium border border-indigo-600/30">
                #{t}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export default function AdvancedToolsPage() {
  const navigate = useNavigate()
  const [activeTab, setActiveTab] = useState('batch')
  const [toast, setToast] = useState(null)

  const PANELS = { batch: BatchPanel, broll: BrollPanel, music: MusicPanel, compose: ComposePanel, hashtag: HashtagPanel }
  const Panel = PANELS[activeTab]

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      {toast && <Toast msg={toast.msg} type={toast.type} onClose={() => setToast(null)} />}

      <header className="flex items-center gap-3 px-4 sm:px-6 lg:px-8 py-4 border-b border-zinc-800">
        <button type="button" onClick={() => navigate(-1)} className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors">
          <ArrowLeft size={20} />
        </button>
        <h1 className="text-lg font-bold text-white sm:text-xl">Advanced Tools</h1>
      </header>

      <div className="overflow-x-auto border-b border-zinc-800 px-4 sm:px-6 lg:px-8">
        <div className="flex gap-1 py-3 min-w-max">
          {TABS.map((tab) => (
            <TabBtn key={tab.id} tab={tab} active={activeTab === tab.id} onClick={() => setActiveTab(tab.id)} />
          ))}
        </div>
      </div>

      <main className="flex-1 px-4 sm:px-6 lg:px-8 py-5 max-w-2xl mx-auto w-full">
        <Panel />
      </main>
    </div>
  )
}
