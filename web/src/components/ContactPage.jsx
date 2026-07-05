import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Send, CheckCircle2, XCircle, LoaderCircle } from 'lucide-react'

function Field({ label, required, children }) {
  return (
    <div>
      <label className="block text-xs font-bold text-zinc-300 mb-1.5">
        {label} {required && <span className="text-red-400">*</span>}
      </label>
      {children}
    </div>
  )
}

export default function ContactPage() {
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [type, setType] = useState('Question')
  const [message, setMessage] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [status, setStatus] = useState(null) // { ok: bool, text: string }

  function validateEmail(e) {
    return /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/.test(e)
  }

  function handleSubmit(e) {
    e.preventDefault()
    if (isSubmitting) return

    if (!name.trim()) { setStatus({ ok: false, text: 'Name is required!' }); return }
    if (!email.trim()) { setStatus({ ok: false, text: 'Email is required!' }); return }
    if (!validateEmail(email.trim())) { setStatus({ ok: false, text: 'Invalid email format!' }); return }
    if (!message.trim()) { setStatus({ ok: false, text: 'Message is required!' }); return }

    setIsSubmitting(true)
    setStatus({ ok: true, text: 'Sending message...' })

    setTimeout(() => {
      setIsSubmitting(false)
      setStatus({ ok: true, text: '✓ Message sent successfully!' })
      setName('')
      setEmail('')
      setPhone('')
      setType('Question')
      setMessage('')
    }, 2000)
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-gray-100 font-['Inter',system-ui,sans-serif] flex flex-col">
      {/* ── Header ── */}
      <header className="flex items-center gap-3 px-4 sm:px-6 lg:px-8 py-4 border-b border-zinc-800">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
        >
          <ArrowLeft size={20} />
        </button>
        <h1 className="text-lg font-bold text-white sm:text-xl">Contact Developer</h1>
      </header>

      {/* ── Form ── */}
      <main className="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 py-6">
        <div className="mx-auto max-w-[600px] space-y-5">
          <p className="text-sm text-zinc-400 leading-relaxed">
            Have questions, suggestions, or feature requests? Send us a message!
          </p>

          <form onSubmit={handleSubmit} className="space-y-4">
            <Field label="Name" required>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Enter your name"
                className="w-full h-10 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
              />
            </Field>

            <Field label="Email" required>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="example@email.com"
                className="w-full h-10 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
              />
            </Field>

            <Field label="Phone">
              <input
                type="text"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+1234567890"
                className="w-full h-10 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
              />
            </Field>

            <Field label="Type" required>
              <select
                value={type}
                onChange={(e) => setType(e.target.value)}
                className="w-full h-10 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent appearance-none"
              >
                <option value="Question">Question</option>
                <option value="Suggestion">Suggestion</option>
                <option value="Feature Request">Feature Request</option>
              </select>
            </Field>

            <Field label="Message" required>
              <textarea
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Write your message..."
                rows={6}
                className="w-full px-3 py-2.5 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-600 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-y"
              />
            </Field>

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full h-12 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:bg-emerald-800 disabled:cursor-not-allowed text-white text-sm font-bold transition-colors flex items-center justify-center gap-2"
            >
              {isSubmitting ? (
                <LoaderCircle size={16} className="animate-spin" />
              ) : (
                <Send size={16} />
              )}
              {isSubmitting ? 'Sending...' : 'Send Message'}
            </button>
          </form>

          {/* Status */}
          {status && (
            <div
              className={`flex items-center justify-center gap-2 text-sm font-medium ${
                status.ok ? 'text-emerald-500' : 'text-red-400'
              }`}
            >
              {status.ok ? <CheckCircle2 size={16} /> : <XCircle size={16} />}
              {status.text}
            </div>
          )}
        </div>
      </main>
    </div>
  )
}
