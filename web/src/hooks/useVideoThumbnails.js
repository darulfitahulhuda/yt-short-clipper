import { useEffect, useRef, useState } from 'react'

/**
 * Extract evenly-spaced video frame thumbnails client-side.
 *
 * Creates a hidden <video> + <canvas>, seeks to N sample points,
 * captures each frame as a data-URL.
 *
 * @param {string}  videoUrl    — video source URL
 * @param {number}  duration    — total duration (seconds)
 * @param {number}  frameCount  — number of thumbnails to extract (default 20)
 * @returns {{ time: number, dataUrl: string }[] | null}  null while loading
 */
export default function useVideoThumbnails(videoUrl, duration, frameCount = 20) {
  const [thumbnails, setThumbnails] = useState(null)
  const videoRef = useRef(null)
  const canvasRef = useRef(null)
  const prevUrl = useRef(null)

  useEffect(() => {
    if (!videoUrl || !duration || duration <= 0) {
      setThumbnails([])
      return
    }

    // Skip if same URL already processed
    if (prevUrl.current === videoUrl && thumbnails) return
    prevUrl.current = videoUrl
    setThumbnails(null)

    let cancelled = false
    const vid = document.createElement('video')
    vid.crossOrigin = 'anonymous'
    vid.src = videoUrl
    vid.preload = 'auto'
    vid.muted = true

    const canvas = document.createElement('canvas')
    canvas.width = 160
    canvas.height = 90
    const ctx = canvas.getContext('2d')

    function capture() {
      if (cancelled) return
      const results = []
      const step = duration / frameCount

      function seekAndCapture(idx) {
        if (cancelled || idx >= frameCount) {
          setThumbnails(results)
          vid.remove()
          return
        }

        const t = idx * step
        vid.currentTime = t
      }

      vid.onseeked = () => {
        if (cancelled) return
        ctx.drawImage(vid, 0, 0, canvas.width, canvas.height)
        results.push({
          time: vid.currentTime,
          dataUrl: canvas.toDataURL('image/jpeg', 0.6),
        })
        seekAndCapture(results.length)
      }

      seekAndCapture(0)
    }

    vid.onloadedmetadata = capture
    vid.onerror = () => { if (!cancelled) setThumbnails([]) }

    videoRef.current = vid
    canvasRef.current = canvas

    return () => {
      cancelled = true
      vid.remove()
    }
  }, [videoUrl, duration, frameCount]) // eslint-disable-line react-hooks/exhaustive-deps

  return thumbnails
}
