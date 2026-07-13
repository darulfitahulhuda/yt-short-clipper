# GAP ANALYSIS: `VideoStudioEditor.jsx` vs OpusClip Reference

---

## 1. LAYOUT & GRID COMPARISON

| Zone | OpusClip | Current Code | Delta |
|------|----------|-------------|-------|
| **Left Panel** | Interactive transcript — scrollable, word-highlighted, click-to-seek, speaker-labeled | **Missing** | Critical |
| **Center Canvas** | Video player + overlay toolbars (crop guidelines, text overlays, subtitle preview, aspect-ratio mask) | Bare `<video>` with native controls | Major |
| **Right Panel** | Properties/Inspector — aspect ratio, font, hook text, captions | Present as `InspectorPanel` | Minor (styling only) |
| **Bottom Area** | Multi-track NLE timeline (video track, audio waveform, text/overlay tracks, zoom slider) | Single-track waveform with trim handles | Critical |
| **Top Toolbar** | Tool buttons: select, crop, text, subtitle, transitions | Header: back + title + render button only | Major |

**Target Layout:**

```
┌─────────────────────────────────────────────────────┐
│  Toolbar: [Select] [Crop] [Text] [Subtitles] [...] │
├────────┬──────────────────────────┬─────────────────┤
│        │                          │                 │
│ TRAN-  │   VIDEO CANVAS           │   INSPECTOR     │
│ SCRIPT │   (with overlay UI)      │   (Properties)  │
│ Panel  │                          │                 │
│ (sync  │                          │                 │
│ words) │                          │                 │
│        │                          │                 │
│ scroll │   ┌──────────────────┐   │                 │
│ ─────  │   │ Play/Pause/Seek  │   │                 │
│ click  │   └──────────────────┘   │                 │
│ seek   │                          │                 │
├────────┴──────────┬───────────────┴─────────────────┤
│  MULTI-TRACK      │   Zoom / Snap / Timeline        │
│  TIMELINE         │   controls                      │
│  [vid] [aud] [txt]│                                 │
└───────────────────┴─────────────────────────────────┘
```

---

## 2. FEATURE DEFICIENCIES (ranked)

### 🔴 Critical — Must Have

1. **Interactive Transcript** (OpusClip signature)
   - Word-by-word highlighted captions synced to playhead
   - Click any word → video seeks there
   - Speaker labels per segment
   - Scrolling follows playback
   - Current: **0 lines for this**

2. **Multi-track Timeline**
   - Multiple vertical layers: video, audio waveform, text overlays, effects
   - Each track independently visible/hidable, with controls (lock, mute, solo)
   - Current: single waveform, no track concept

3. **Canvas Overlay UI**
   - Playhead scrubber bar overlaid on video (not browser native)
   - Aspect-ratio crop mask with guidelines
   - Text overlay preview rendered on canvas
   - Caption preview rendered on canvas
   - Current: bare `<video controls>`

### 🟠 Major — Should Have

4. **Playhead Sync** across transcript ↔ timeline ↔ canvas
   - One playhead position drives highlight in transcript, cursor on timeline, current frame
   - Current: no playhead on timeline, no transcript

5. **Zoomable Timeline**
   - Zoom slider to compress/expand waveform view
   - Current: fixed `minPxPerSec: 50`

6. **Custom Transport Controls**
   - Play/Pause with spacebar
   - Frame-stepping (← →)
   - Speed control (0.5x, 1x, 2x)
   - Jog/shuttle
   - Current: native `<video>` controls only

### 🟡 Nice to Have

7. **Undo/Redo** for trim operations
8. **Snap-to** markers or trim boundaries
9. **Keyboard shortcuts** overlay
10. **Contextual right-click menus** on timeline

---

## 3. ACTIONABLE ROADMAP

### Step 1 (DONE) — InteractiveTranscript Component

**File:** `src/components/InteractiveTranscript.jsx`

Wired into `VideoStudioEditor.jsx`:
- Grid: `lg:grid-cols-3` → `lg:grid-cols-[280px_1fr_280px]`
- Left column: transcript panel (hidden on mobile)
- State: `currentTime`, `handleSeek`, `transcriptBlocks`
- Fetches `/api/sessions/{id}/clips/{id}/transcript` on mount

**Flagship feature:** Word-level highlight sync'd to playback, click-to-seek, auto-scroll, speaker labels.

---

### Step 2 (NEXT) — Custom Transport Controls

Replace `<video controls>` with custom overlay toolbar:
- Play/Pause button + spacebar binding
- Custom seek bar with draggable playhead (sync'd to transcript + timeline)
- Frame-stepping via ← → keys
- Speed toggle (0.5×, 1×, 1.5×, 2×)
- Aspect-ratio crop mask overlay on canvas
- Time display (current / duration)

**Files:** `src/components/TransportControls.jsx` (new), `VideoStudioEditor.jsx` (refactor)

---

### Step 3 — Multi-track Timeline

Extend `VideoTimeline.jsx` into track-based model:
- **Track 1:** Video thumbnails strip (frame previews at intervals)
- **Track 2:** Audio waveform (existing, with vertical resize handle)
- **Track 3:** Text/overlay markers (caption blocks shown as colored bars)
- Zoom slider in timeline header
- Snap-to trim boundaries
- Track toggle (visibility/lock) controls per track

**Files:** `src/components/TimelineTrack.jsx` (new), `VideoTimeline.jsx` (refactor)

---

### Step 4 — Canvas Overlay System

Rendered on top of the video element:
- Crop aspect-ratio mask overlay (shaded dead zones, 9:16 / 16:9)
- Caption preview: live-rendered text overlay matching output style
- Hook text position preview
- Resize handles for text elements

**Files:** `src/components/CanvasOverlay.jsx` (new)

---

### Step 5 — Toolbar & Keyboard Shortcuts

- Toolbar row under header: [Select] [Crop] [Text] [Captions] [Transitions]
- Active tool highlights, cursor changes per tool
- Keyboard shortcut cheat sheet (press `?` to toggle)
- Undo/redo stack for trim and overlay operations

**Files:** `src/components/EditorToolbar.jsx` (new), `src/hooks/useKeyboardShortcuts.js` (new)

---

## 4. PERFORMANCE NOTES

- **Memo boundaries:** `InspectorPanel`, `VideoTimeline`, `InteractiveTranscript` — all memo'd, only re-render on relevant prop changes
- **`currentTime`** drives transcript highlight every frame — `InteractiveTranscript` uses pure computation (no state, no re-render cascading) to find active word
- **Wavesurfer** uses `MediaElement` backend (shares the same `<video>` element — no double decoding)
- **TimerDisplay** uses isolated `requestAnimationFrame` loop — parent never re-renders on time changes

