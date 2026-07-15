import axios from 'axios'

const BASE_URL = 'http://localhost:8000'

const client = axios.create({
  baseURL: BASE_URL,
  timeout: 600000,
  headers: { 'Content-Type': 'application/json' },
})

client.interceptors.response.use(
  (res) => res,
  (err) => {
    console.error(`[API] ${err.config?.method?.toUpperCase()} ${err.config?.url} failed:`, err.response?.data || err.message)
    return Promise.reject(err)
  }
)

const api = {
  /** Start manual clip processing with user-defined timestamps */
  processManual(payload) {
    return client.post('/api/process-manual', payload)
  },

  /** Start full AI pipeline: download → find highlights → process clips */
  processAI(payload) {
    return client.post('/api/process-ai', payload)
  },

  /** Poll task status for live progress */
  getStatus(taskId) {
    return client.get(`/api/status/${taskId}`)
  },

  /** Cancel a running or pending task */
  cancelTask(taskId) {
    return client.post(`/api/cancel/${taskId}`)
  },

  /** Fetch current settings from the backend */
  getSettings() {
    return client.get('/api/settings')
  },

  /** Save settings to the backend */
  saveSettings(settings) {
    return client.post('/api/settings/save', { settings })
  },

  /** List processed videos */
  getVideos() {
    return client.get('/api/videos')
  },

  /** List session folders (desktop-style) */
  getSessions() {
    return client.get('/api/sessions')
  },

  /** Get full session data (highlights, details) */
  getSession(id) {
    return client.get(`/api/sessions/${id}`)
  },

  /** Download source video for a session */
  downloadSource(sessionId) {
    return client.post(`/api/sessions/${sessionId}/download`)
  },

  /** Render video from edit decisions JSON */
  renderVideo(payload) {
    return client.post('/api/render', payload, { timeout: 600000 })
  },

  /** Fetch available subtitles for a YouTube URL */
  getSubtitles(url) {
    return client.get('/api/subtitles', { params: { url } })
  },

  /** Check cookies.txt status on server */
  getCookiesStatus() {
    return client.get('/api/cookies/status')
  },

  /** AI highlight extraction from transcript */
  findHighlights(payload) {
    return client.post('/api/highlights/find', payload, { timeout: 1200000 })
  },

  /** Queue processing for selected highlights */
  processSelectedHighlights(payload) {
    return client.post('/api/highlights/process-selected', payload)
  },

  /** Generate SEO metadata for a clip */
  generateSEO(payload) {
    return client.post('/api/seo', payload)
  },

  /** Add TTS hook to a video */
  addHook(payload) {
    return client.post('/api/hook/add', payload)
  },

  /** Upload video to YouTube */
  uploadYouTube(payload) {
    return client.post('/api/upload/youtube', payload)
  },

  /** Upload video to Facebook */
  uploadFacebook(payload) {
    return client.post('/api/upload/facebook', payload)
  },

  /** Upload video via Repliz (multi-platform) */
  uploadRepliz(payload) {
    return client.post('/api/upload/repliz', payload)
  },

  /** Edit credit overlay */
  editCredits(payload) {
    return client.post('/api/credit/edit', payload)
  },

  /** Batch YouTube upload */
  uploadYouTubeBatch(payload) {
    return client.post('/api/upload/youtube/batch', payload)
  },

  /** Batch SEO generation */
  generateSEOBatch(payload) {
    return client.post('/api/seo/batch', payload)
  },

  /** Backend health check */
  getHealth() {
    return client.get('/api/health')
  },

  /** GPU / hardware encoder detection */
  getGpuStatus() {
    return client.get('/api/gpu/detect')
  },

  /** Batch process multiple URLs */
  batchProcess(payload) {
    return client.post('/api/batch/process', payload)
  },

  /** Inject B-roll overlays */
  injectBroll(payload) {
    return client.post('/api/broll/inject', payload)
  },

  /** Mix background music with ducking */
  mixMusic(payload) {
    return client.post('/api/music/mix', payload)
  },

  /** Compose/merge multiple clips into one video */
  composeClips(payload) {
    return client.post('/api/compose', payload)
  },

  /** Research hashtag suggestions */
  researchHashtags(payload) {
    return client.post('/api/hashtag/research', payload)
  },

  /** Save SEO metadata to clip's data.json */
  saveSEO(sessionId, clipId, payload) {
    return client.post(`/api/sessions/${sessionId}/clips/${clipId}/seo`, payload)
  },
}

export default api
