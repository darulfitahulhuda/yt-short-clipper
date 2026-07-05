import { useState } from 'react'
import { Eye, EyeOff } from 'lucide-react'

export function Toggle({ checked, onChange, label }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={onChange}
      className="flex items-center gap-2.5"
    >
      <span className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full border-2 border-transparent transition-colors ${
        checked ? 'bg-indigo-600' : 'bg-zinc-700'
      }`}>
        <span className={`pointer-events-none inline-block h-4 w-4 rounded-full bg-white shadow-sm ring-0 transition-transform ${
          checked ? 'translate-x-4' : 'translate-x-0'
        }`} />
      </span>
      {label && <span className="text-sm font-medium text-zinc-200">{label}</span>}
    </button>
  )
}

export function Input({ label, sublabel, type = 'text', placeholder, value, onChange, button, passwordToggle }) {
  const [showPassword, setShowPassword] = useState(false)
  const isPassword = type === 'password'

  return (
    <div>
      {label && (
        <div className="flex items-center justify-between mb-1">
          <label className="text-xs font-bold text-zinc-300">{label}</label>
          {sublabel && <span className="text-[10px] text-zinc-500">{sublabel}</span>}
        </div>
      )}
      <div className="flex gap-2">
        <div className="relative flex-1">
          <input
            type={isPassword && !showPassword ? 'password' : 'text'}
            value={value}
            onChange={onChange}
            placeholder={placeholder}
            className="w-full h-9 px-3 rounded-lg bg-zinc-900 border border-zinc-700 text-sm text-zinc-200 placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent pr-8"
          />
          {isPassword && passwordToggle && (
            <button
              type="button"
              onClick={() => setShowPassword(!showPassword)}
              className="absolute right-2 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-zinc-300"
            >
              {showPassword ? <EyeOff size={14} /> : <Eye size={14} />}
            </button>
          )}
        </div>
        {button && button}
      </div>
    </div>
  )
}

export function SliderInput({ label, value, onChange, min, max, step, suffix }) {
  return (
    <div>
      <div className="flex items-center justify-between mb-1.5">
        <label className="text-xs font-bold text-zinc-300">{label}</label>
        <span className="text-xs text-zinc-400">{Math.round(value * (suffix === '%' ? 1 : 10) / 10)}{suffix}</span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        className="w-full h-1.5 rounded-full appearance-none cursor-pointer bg-zinc-700 accent-indigo-500"
      />
    </div>
  )
}

export function Card({ children, className = '' }) {
  return (
    <div className={`bg-zinc-900 rounded-xl border border-zinc-800 p-4 ${className}`}>
      {children}
    </div>
  )
}

export function NestedTabButton({ label, active, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
        active ? 'bg-zinc-700 text-white' : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800'
      }`}
    >
      {label}
    </button>
  )
}
