import { memo } from 'react'
import { Eye, EyeOff } from 'lucide-react'

/**
 * Reusable timeline track row wrapper.
 *
 * Props:
 *   label       — track name
 *   height      — row height in px (default 80)
 *   visible     — boolean
 *   onToggleVisibility — () => void (optional — omit to hide toggle)
 *   children    — track content
 */
const TimelineTrack = memo(function TimelineTrack({
  label,
  height = 80,
  visible = true,
  onToggleVisibility,
  children,
}) {
  return (
    <div className="flex border-b border-zinc-800/40 last:border-b-0">
      {/* Track label column */}
      <div className="w-14 shrink-0 flex items-center gap-1 px-1.5 border-r border-zinc-800/40 bg-zinc-900/50">
        {onToggleVisibility && (
          <button
            onClick={onToggleVisibility}
            className="p-0.5 rounded text-zinc-600 hover:text-zinc-300 transition-colors"
            title={visible ? 'Hide track' : 'Show track'}
          >
            {visible ? <Eye size={11} /> : <EyeOff size={11} />}
          </button>
        )}
        <span className="text-[10px] font-medium text-zinc-600 truncate leading-none">
          {label}
        </span>
      </div>

      {/* Content area */}
      <div
        className="flex-1 relative overflow-hidden"
        style={{ height: `${height}px` }}
      >
        {visible && children}
      </div>
    </div>
  )
})

export default TimelineTrack
