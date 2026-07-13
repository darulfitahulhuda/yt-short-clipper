import { useEffect } from 'react'

/**
 * Keyboard shortcuts for video editor.
 *   Space — toggle play/pause
 *   ←     — frame back
 *   →     — frame forward
 *
 * Props:
 *   onPlayToggle  — () => void
 *   onStepFrame   — (dir: -1 | 1) => void
 */
export default function useKeyboardShortcuts({ onPlayToggle, onStepFrame }) {
  useEffect(() => {
    function handleKey(e) {
      // Don't capture when typing in inputs/textareas
      const tag = document.activeElement?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return

      switch (e.code) {
        case 'Space':
          e.preventDefault()
          onPlayToggle?.()
          break
        case 'ArrowLeft':
          e.preventDefault()
          onStepFrame?.(-1)
          break
        case 'ArrowRight':
          e.preventDefault()
          onStepFrame?.(1)
          break
      }
    }

    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [onPlayToggle, onStepFrame])
}
