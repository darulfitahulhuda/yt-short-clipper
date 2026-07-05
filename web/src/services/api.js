import axios from 'axios'

const BASE_URL = 'http://localhost:8000'

const client = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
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
    return client.post('/api/settings/save', settings)
  },

  /** List processed videos (stub — backend endpoint to be implemented) */
  getVideos() {
    return client.get('/api/videos')
  },
}

export default api
