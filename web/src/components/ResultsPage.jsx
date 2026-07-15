import { useState, useEffect } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { Play, FolderOpen, Video, ArrowLeft, LoaderCircle, CheckCircle2, XCircle } from 'lucide-react'
import api from '../services/api'
import SEOMetadataModal from './ui/SEOMetadataModal'
import YouTubeUploadModal from './ui/YouTubeUploadModal'
import TikTokUploadModal from './ui/TikTokUploadModal'
import CreditEditorModal from './ui/CreditEditorModal'

const MOCK_CLIPS = [
  { id: 1, title: 'Sindiran Tajam Olahraga di Indonesia — Full Pembahasan', hook_text: 'Kita semua tahu, olahraga di Indonesia tuh...', duration: 38, folder: 'clip_001', video_path: '' },
  { id: 2, title: 'Reaksi Publik Soal Keputusan Kontroversial', hook_text: 'Publik langsung bereaksi keras...', duration: 29, folder: 'clip_002', video_path: '' },
  { id: 3, title: 'Momen Tak Terduga yang Bikin Ngakak', hook_text: 'Nggak ada yang nyangka...', duration: 22, folder: 'clip_003', video_path: '' },
]

function SmallBtn({ children, className = '', onClick, loading, disabled }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled || loading}
      className={`flex items-center justify-center gap-1 px-2.5 py-1.5 rounded-md text-[10px] font-bold leading-none transition-colors disabled:opacity-40 disabled:cursor-not-allowed ${className}`}
    >
      {loading ? <LoaderCircle size={11} className="animate-spin" /> : children}
    </button>
  )
}

function Toast({ message, type, onClose }) {
  if (!message) return null
  useEffect(() => { const t = setTimeout(onClose, 3000); return () => clearTimeout(t) }, [message])
  return (
    <div className={`fixed top-4 right-4 z-50 flex items-center gap-2 px-4 py-3 rounded-xl shadow-lg text-sm font-medium transition-all ${
      type === 'success' ? 'bg-emerald-800 text-emerald-100 border border-emerald-700' : 'bg-red-800 text-red-100 border border-red-700'
    }`}>
      {type === 'success' ? <CheckCircle2 size={16} /> : <XCircle size={16} />}
      {message}
    </div>
  )
}

export default function ResultsPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const routeClips = location.state?.clips

  const [clips, setClips] = useState(routeClips || [])
  const [loading, setLoading] = useState(!routeClips)
  const [busy, setBusy] = useState({})
  const [seoCache, setSeoCache] = useState({})
  const [toast, setToast] = useState(null)
  const [sessionId, setSessionId] = useState(location.pathname.match(/studio\/([^/]+)\/results/)?.[1] || '')

  // Fetch from task status then session API if routeState is missing (page refresh)
  useEffect(() => {
    if (routeClips) return
    const taskId = location.pathname.match(/studio\/([^/]+)\/results/)?.[1]
    if (!taskId) { setLoading(false); return }

    async function load() {
      // Try task status first (for render task IDs); fallback to session API
      try {
        const taskResp = await fetch(`http://localhost:8000/api/status/${taskId}`)
        if (taskResp.ok) {
          const task = await taskResp.json()
          const realSessionId = task.session_id || taskId
          setSessionId(realSessionId)
          const sessResp = await fetch(`http://localhost:8000/api/sessions/${realSessionId}`)
          if (sessResp.ok) {
            const data = await sessResp.json()
            if (data?.highlights?.length) {
              setClips(data.highlights.map((h, i) => ({
                id: h.id || (i + 1),
                title: h.title || `Highlight #${i + 1}`,
                hook_text: h.hook_text || '',
                duration: Math.round(h.duration_seconds || 10),
                folder: h.id || `clip_${String(i + 1).padStart(3, '0')}`,
                video_path: '',
              })))
              setLoading(false)
              return
            }
          }
        }
      } catch { /* fall through to session-only fetch */ }

      // Fallback: taskId is a session ID (e.g. from SessionBrowserPage navigation)
      try {
        setSessionId(taskId)
        const sessResp = await fetch(`http://localhost:8000/api/sessions/${taskId}`)
        if (sessResp.ok) {
          const data = await sessResp.json()
          if (data?.highlights?.length) {
            setClips(data.highlights.map((h, i) => ({
              id: h.id || (i + 1),
              title: h.title || `Highlight #${i + 1}`,
              hook_text: h.hook_text || '',
              duration: Math.round(h.duration_seconds || 10),
              folder: h.id || `clip_${String(i + 1).padStart(3, '0')}`,
              video_path: '',
            })))
          }
        }
      } catch { /* silent */ }
      setLoading(false)
    }
    load()
  }, [])
  const [modalClip, setModalClip] = useState(null)
  const [modalType, setModalType] = useState(null)

  function showToast(msg, type = 'success') { setToast({ msg, type }) }

  async function callApi(clipId, action, apiFn, successMsg) {
    const key = `${clipId}_${action}`
    if (busy[key]) return
    setBusy((prev) => ({ ...prev, [key]: true }))
    try {
      await apiFn()
      showToast(successMsg || `${action} succeeded`, 'success')
    } catch (err) {
      showToast(err.response?.data?.detail || err.message || `${action} failed`, 'error')
    } finally {
      setBusy((prev) => ({ ...prev, [key]: false }))
    }
  }

  function openModal(clip, type) {
    setModalClip(clip)
    setModalType(type)
  }

  function closeModal() {
    setModalClip(null)
    setModalType(null)
  }

  function handlePlay(clip) { console.log('[Play] Opening:', clip.title) }
  function handleOpenFolder(clip) { console.log('[Folder] Opening:', clip.folder) }

  const [seoPlatform, setSeoPlatform] = useState('youtube')

  async function handleSEOGenerate(clip) {
    const key = `seo_${clip.id}`
    if (busy[key]) return null
    setBusy((prev) => ({ ...prev, [key]: true }))
    try {
      const { data } = await api.generateSEO({
        clip_data: {
          title: clip.title,
          hook_text: clip.hook_text,
          transcript_text: clip.transcript_text || '',
        },
        session_id: sessionId,
        clip_id: clip.id,
        platform: seoPlatform,
        research_tags: false,
      })
      setSeoCache((prev) => ({ ...prev, [clip.id]: data.seo }))
      showToast('SEO generated', 'success')
      return data.seo
    } catch (err) {
      showToast(err.response?.data?.detail || err.message || 'SEO failed', 'error')
      return null
    } finally {
      setBusy((prev) => ({ ...prev, [key]: false }))
    }
  }

  async function handleTrendingTags(clip) {
    const key = `trending_${clip.id}`
    if (busy[key]) return null
    setBusy((prev) => ({ ...prev, [key]: true }))
    try {
      const { data } = await api.researchHashtags({
        clip_title: clip.title || 'Untitled',
        hook_text: clip.hook_text || '',
        transcript_text: clip.transcript_text || '',
        platform: seoPlatform,
        max_tags: 15,
      })
      showToast(`${data.total} trending tags found`, 'success')
      return data.hashtags
    } catch (err) {
      showToast(err.response?.data?.detail || err.message || 'Trending research failed', 'error')
      return null
    } finally {
      setBusy((prev) => ({ ...prev, [key]: false }))
    }
  }

  async function handleSEOSave(clip, seoData) {
    if (!sessionId || !clip?.id) {
      showToast('Missing session or clip info for save', 'error')
      return false
    }
    try {
      await api.saveSEO(sessionId, clip.id, {
        youtube_title: seoData.title || '',
        youtube_description: seoData.description || '',
        youtube_tags: (seoData.tags || '').split(',').map(t => t.trim()).filter(Boolean),
      })
      showToast('SEO saved to clip', 'success')
      return true
    } catch (err) {
      showToast(err.response?.data?.detail || err.message || 'Save failed', 'error')
      return false
    }
  }

  async function handleHook(clip) {
    const vp = clip.video_path || ''
    await callApi(clip.id, 'hook', () => api.addHook({
      video_path: vp || '/tmp/mock.mp4',
      hook_text: clip.hook_text || 'Check this out!',
      output_path: '',
    }), 'Hook added')
  }

  async function handleUploadYT(payload) {
    await callApi('modal', 'yt', () => api.uploadYouTube(payload), 'Uploaded to YouTube')
    closeModal()
  }

  async function handleUploadTikTok(payload) {
    await callApi('modal', 'tiktok', () => api.uploadYouTube ? api.uploadYouTube(payload) : api.uploadFacebook(payload), 'Uploaded to TikTok')
    closeModal()
  }

  async function handleUploadFB(clip) {
    const vp = clip.video_path || ''
    await callApi(clip.id, 'fb', () => api.uploadFacebook({
      video_path: vp || '/tmp/mock.mp4',
      title: clip.title,
      description: clip.hook_text || '',
    }), 'Uploaded to Facebook')
  }

  async function handleUploadRepliz(clip) {
    const vp = clip.video_path || ''
    await callApi(clip.id, 'repliz', () => api.uploadRepliz({
      video_path: vp || '/tmp/mock.mp4',
      title: clip.title,
      description: clip.hook_text || '',
      platforms: ['youtube', 'tiktok', 'instagram'],
    }), 'Uploaded via Repliz')
  }

  async function handleCredit(payload) {
    await callApi('modal', 'credit', () => api.editCredits(payload), 'Credit added')
    closeModal()
  }

  function isBusy(clipId, action) { return !!busy[`${clipId}_${action}`] }

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      {toast && <Toast message={toast.msg} type={toast.type} onClose={() => setToast(null)} />}

      <header className="flex items-center justify-between px-4 sm:px-6 lg:px-8 py-4 border-b border-zinc-800">
        <h1 className="text-xl font-bold text-white sm:text-2xl">📋 Results</h1>
        <div className="flex items-center gap-2">
          <button type="button" onClick={async () => { for (const c of clips) { await handleSEOGenerate(c) }}}
            className="px-3 py-1.5 rounded-lg bg-purple-700 hover:bg-purple-600 text-white text-[11px] font-bold transition-colors">📝 SEO All</button>
          <button type="button" onClick={async () => { for (const c of clips) { await callApi(c.id, 'yt', () => api.uploadYouTube({ video_path: c.video_path || '/tmp/mock.mp4', title: c.title, description: c.hook_text || '', tags: ['shorts'], privacy_status: 'private' }), 'Uploaded to YT') }}}
            className="px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-500 text-white text-[11px] font-bold transition-colors">📤 Upload All to YT</button>
          <button type="button" className="px-3 py-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 text-white text-[11px] font-bold transition-colors">🔢 Token Usage</button>
        </div>
      </header>

      <main className="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 py-4 max-w-5xl mx-auto w-full">
        {clips.length === 0 ? (
          <div className="flex items-center justify-center h-64"><p className="text-zinc-500 text-sm">No clips found</p></div>
        ) : (
          <div className="space-y-3">
            {clips.map((clip) => (
              <div key={clip.id} className="flex items-center gap-4 bg-zinc-900 rounded-xl border border-zinc-800 p-3">
                <div className="w-[120px] h-[80px] shrink-0 rounded-lg bg-zinc-800 flex items-center justify-center border border-zinc-700">
                  <Video size={24} className="text-zinc-600" />
                </div>
                <div className="flex-1 min-w-0">
                  <h3 className="text-sm font-bold text-white truncate">{clip.title.slice(0, 40)}{clip.title.length > 40 ? '...' : ''}</h3>
                  <p className="text-xs text-zinc-400 truncate mt-0.5">Hook: {clip.hook_text}</p>
                  <p className="text-[11px] text-zinc-500 mt-0.5">Duration: {clip.duration}s</p>
                </div>
                <div className="flex flex-wrap items-center gap-1.5 shrink-0 max-w-[420px]">
                  <button type="button" onClick={() => handlePlay(clip)} className="flex items-center justify-center w-8 h-7 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-300"><Play size={13} /></button>
                  <button type="button" onClick={() => handleOpenFolder(clip)} className="flex items-center justify-center w-8 h-7 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-300"><FolderOpen size={13} /></button>
                  <SmallBtn onClick={() => handleUploadRepliz(clip)} loading={isBusy(clip.id, 'repliz')} className="bg-purple-700 hover:bg-purple-600 text-white">📤 Repliz</SmallBtn>
                  <SmallBtn onClick={() => openModal(clip, 'yt')} className="bg-red-600 hover:bg-red-500 text-white">⬆️ YT</SmallBtn>
                  <SmallBtn onClick={() => openModal(clip, 'tiktok')} className="bg-black hover:bg-zinc-800 text-white border border-zinc-700">🎵 TikTok</SmallBtn>
                  <SmallBtn onClick={() => handleUploadFB(clip)} loading={isBusy(clip.id, 'fb')} className="bg-blue-600 hover:bg-blue-500 text-white">📘 FB</SmallBtn>
                  <SmallBtn onClick={() => openModal(clip, 'seo')} className="bg-purple-700 hover:bg-purple-600 text-white">📝 SEO</SmallBtn>
                  <SmallBtn onClick={() => handleHook(clip)} loading={isBusy(clip.id, 'hook')} className="bg-orange-500 hover:bg-orange-400 text-white">🎤 Hook</SmallBtn>
                  <SmallBtn onClick={() => handleUploadRepliz(clip)} loading={isBusy(clip.id, 'repliz')} className="bg-purple-700 hover:bg-purple-600 text-white">🎤 MP3</SmallBtn>
                  <SmallBtn onClick={() => openModal(clip, 'credit')} className="bg-teal-600 hover:bg-teal-500 text-white">🏷️ Credit</SmallBtn>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>

      <footer className="border-t border-zinc-800 px-4 sm:px-6 lg:px-8 py-3">
        <div className="max-w-5xl mx-auto flex gap-3">
          <button type="button" onClick={() => navigate(-1)} className="flex-1 flex items-center justify-center gap-2 h-12 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm font-bold"><ArrowLeft size={16} /> Back</button>
          <button type="button" className="flex-1 flex items-center justify-center gap-2 h-12 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm font-bold"><FolderOpen size={16} /> Open Folder</button>
          <button type="button" onClick={() => navigate('/')} className="flex-1 flex items-center justify-center gap-2 h-12 rounded-xl bg-green-600 hover:bg-green-500 text-white text-sm font-bold">🏠 New Clip</button>
        </div>
      </footer>

      <SEOMetadataModal
        isOpen={modalType === 'seo'} onClose={closeModal}
        clip={modalClip}
        existingSEO={seoCache[modalClip?.id]}
        onSEOGenerate={() => handleSEOGenerate(modalClip)}
        onTrendingTags={() => handleTrendingTags(modalClip)}
        onSave={(seoData) => handleSEOSave(modalClip, seoData)}
        platform={seoPlatform}
        onPlatformChange={setSeoPlatform}
      />
      <YouTubeUploadModal isOpen={modalType === 'yt'} onClose={closeModal} clip={modalClip} onUpload={handleUploadYT} uploading={isBusy('modal', 'yt')} />
      <TikTokUploadModal isOpen={modalType === 'tiktok'} onClose={closeModal} clip={modalClip} onUpload={handleUploadTikTok} uploading={isBusy('modal', 'tiktok')} />
      <CreditEditorModal isOpen={modalType === 'credit'} onClose={closeModal} clip={modalClip} onApply={handleCredit} applying={isBusy('modal', 'credit')} />
    </div>
  )
}
