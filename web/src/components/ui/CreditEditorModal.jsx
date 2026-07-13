import { useState, useEffect } from 'react'
import { X, LoaderCircle } from 'lucide-react'

const COLORS = ['white', 'yellow', 'red', 'cyan', 'lime', 'orange']

export default function CreditEditorModal({ isOpen, onClose, clip, onApply, applying }) {
  const [text, setText] = useState('Thanks for watching!')
  const [size, setSize] = useState(0.03)
  const [opacity, setOpacity] = useState(0.7)
  const [color, setColor] = useState('white')
  const [posX, setPosX] = useState(0.5)
  const [posY, setPosY] = useState(0.9)

  useEffect(() => {
    if (isOpen) { setText('Thanks for watching!'); setSize(0.03); setOpacity(0.7); setColor('white'); setPosX(0.5); setPosY(0.9) }
  }, [isOpen])

  if (!isOpen) return null

  async function handleApply() {
    if (!text.trim()) return
    await onApply({
      video_path: clip?.video_path || '',
      credit_settings: { text: text.trim(), position_x: posX, position_y: posY, size, opacity, color, box: false },
    })
  }

  const previewStyle = {
    color: color === 'white' ? '#fff' : color === 'yellow' ? '#fbbf24' : color === 'red' ? '#ef4444' : color === 'cyan' ? '#22d3ee' : color === 'lime' ? '#a3e635' : '#fb923c',
    fontSize: `${size * 200}px`,
    opacity,
    textShadow: '0 1px 3px rgba(0,0,0,0.8)',
    textAlign: 'center',
    padding: '4px 8px',
    borderRadius: '4px',
    background: 'rgba(0,0,0,0.3)',
    maxWidth: '90%',
    overflow: 'hidden',
    whiteSpace: 'nowrap',
    textOverflow: 'ellipsis',
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={onClose}>
      <div className="bg-zinc-900 border border-zinc-700 rounded-2xl shadow-2xl w-full max-w-md mx-4 max-h-[85vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between p-5 border-b border-zinc-800">
          <h2 className="text-base font-bold text-white">🏷️ Credit Editor</h2>
          <button type="button" onClick={onClose} className="p-1 rounded-lg text-zinc-500 hover:text-zinc-300 hover:bg-zinc-800"><X size={18} /></button>
        </div>
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1">Credit Text</label>
            <textarea value={text} onChange={(e) => setText(e.target.value)} rows={2} className="w-full px-3 py-2 rounded-lg bg-zinc-800 border border-zinc-700 text-sm text-zinc-200 focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-y" />
          </div>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-2">Preview (9:16)</label>
            <div className="w-full aspect-[9/16] max-h-[200px] bg-black rounded-lg border border-zinc-700 flex items-end justify-center p-2 overflow-hidden" style={{ background: 'linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%)' }}>
              <div style={previewStyle}>{text || 'Credit Text'}</div>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">X Position</label>
              <input type="range" min="0" max="1" step="0.01" value={posX} onChange={(e) => setPosX(parseFloat(e.target.value))} className="w-full h-1.5 accent-indigo-500" />
            </div>
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Y Position</label>
              <input type="range" min="0.5" max="1" step="0.01" value={posY} onChange={(e) => setPosY(parseFloat(e.target.value))} className="w-full h-1.5 accent-indigo-500" />
            </div>
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Size: {size.toFixed(2)}</label>
              <input type="range" min="0.015" max="0.08" step="0.001" value={size} onChange={(e) => setSize(parseFloat(e.target.value))} className="w-full h-1.5 accent-indigo-500" />
            </div>
            <div>
              <label className="block text-xs font-bold text-zinc-300 mb-1">Opacity: {Math.round(opacity * 100)}%</label>
              <input type="range" min="0.1" max="1" step="0.05" value={opacity} onChange={(e) => setOpacity(parseFloat(e.target.value))} className="w-full h-1.5 accent-indigo-500" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-bold text-zinc-300 mb-1.5">Color</label>
            <div className="flex gap-2">
              {COLORS.map((c) => (
                <button key={c} onClick={() => setColor(c)} className={`w-7 h-7 rounded-full border-2 ${color === c ? 'border-white' : 'border-transparent'}`}
                  style={{ backgroundColor: c === 'white' ? '#fff' : c === 'yellow' ? '#fbbf24' : c === 'red' ? '#ef4444' : c === 'cyan' ? '#22d3ee' : c === 'lime' ? '#a3e635' : '#fb923c' }} />
              ))}
            </div>
          </div>
        </div>
        <div className="flex gap-3 p-5 border-t border-zinc-800">
          <button type="button" onClick={onClose} className="flex-1 py-2.5 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm font-medium">Cancel</button>
          <button type="button" onClick={handleApply} disabled={applying || !text.trim()} className="flex-1 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 disabled:bg-zinc-700 text-white text-sm font-bold flex items-center justify-center gap-2">
            {applying && <LoaderCircle size={14} className="animate-spin" />}
            {applying ? 'Applying...' : 'Apply Credit'}
          </button>
        </div>
      </div>
    </div>
  )
}
