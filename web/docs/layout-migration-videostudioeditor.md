# Layout Migration: `VideoStudioEditor.jsx` → `react-video-editor` Reference

Migrate `return()` JSX layout to match `react-video-editor/src/components/editor/editor.tsx` structure. Zero state/logic changes — only UI shell.

---

## Before vs After

```
Before (custom flex)                    After (reference grid)
─────────────────────                   ─────────────────────
┌─ h-screen w-full ────────────┐        ┌─ h-screen w-screen ───────────┐
│ [header]       flex row      │        │ [header]     grid-cols-3      │
│  back  title        render   │        │  back/title | timer | render  │
├──────────────────────────────┤        ├───────────────────────────────┤
│ flex-row overflow-hidden     │        │ flex-row min-h-0 overflow-hid │
│ ┌────────┬────────┬────────┐ │        │ ┌────────┬────────┬─────────┐│
│ │Transcript│Center │Inspector││        │ │Transcript│Center │Inspector││
│ │  w-80  │flex-col│ w-80   ││        │ │  w-80  │flex-col│  w-80   ││
│ │        │┌──────┐│        ││        │ │        │min-w-0 │         ││
│ │        ││Video ││        ││        │ │        │h-full  │         ││
│ │        ││Canvas││        ││        │ │        │┌──────┐│         ││
│ │        │└──────┘│        ││        │ │        ││Canvas││         ││
│ │        │┌──────┐│        ││        │ │        ││flex-1││         ││
│ │        ││Trans ││        ││        │ │        ││min-h-0││         ││
│ │        │└──────┘│        ││        │ │        │└──────┘│         ││
│ │        │┌──────┐│        ││        │ │        │┌──────┐│         ││
│ │        ││Timeln││        ││        │ │        ││Trans ││         ││
│ │        │└──────┘│        ││        │ │        │└──────┘│         ││
│ └────────┴────────┴────────┘│        │ │        │┌──────┐│         ││
└──────────────────────────────┘        │ │        ││Timeln││         ││
                                         │ │        │└──────┘│         ││
                                         │ └────────┴────────┴─────────┘│
                                         └───────────────────────────────┘
```

## Key Structural Changes

| Layer | Old | New | Why |
|---|---|---|---|
| Root container | `h-screen w-full flex flex-col` | `h-screen w-screen flex flex-col overflow-hidden` | Reference uses `w-screen`. `overflow-hidden` prevents scrollbar jank. |
| Background | `bg-black + radial-gradient(...)` | `bg-black` (clean) | Gradient removed — reference uses solid `bg-background`. Kept `bg-black` for dark theme. |
| Header | `flex items-center justify-between h-12` | `h-12 border-b shrink-0` → inner `h-full grid grid-cols-3 items-center px-4` | Reference uses 3-column grid: left (nav), center (project name), right (actions). |
| Middle row | `flex-1 flex flex-row overflow-hidden` | `flex-1 min-h-0 flex flex-row overflow-hidden` | `min-h-0` critical — lets flex child shrink below content height for scroll. |
| Center column | `flex-1 flex flex-col overflow-hidden` | `flex-1 min-w-0 h-full flex flex-col overflow-hidden` | `min-w-0` prevents center from expanding beyond available width. `h-full` explicit height fill. |
| Canvas area | `flex-1 flex items-center justify-center overflow-hidden px-4 py-2` | `flex-1 min-h-0 flex items-center justify-center overflow-hidden px-4 py-2` | `min-h-0` allows canvas to shrink when timeline/transport take space. |
| Side panels | `w-80 shrink-0 border-r/l` | Same | Already matches reference sidebar pattern. |

## Tailwind Classes Added from Reference

| Class | Where | Purpose |
|---|---|---|
| `w-screen` | Root | Full viewport width (match reference) |
| `min-h-0` | Middle row, canvas | Fixes flex overflow — allows child to shrink |
| `min-w-0` | Center column | Prevents center from overflowing on small screens |
| `h-full` | Center column | Explicit fill height for flex column |
| `shrink-0` | Header, transport, timeline | Prevents these from collapsing in flex |
| `grid grid-cols-3 items-center px-4` | Header inner | Reference 3-column header layout |
| `hidden sm:inline` | Session ID in header | Responsive — hides on mobile |

## What DIDN'T Change

- All 17 `useState` hooks
- All `useEffect` blocks (transcript fetch, fallback chain reset)
- All callbacks (`handleExport`, `handleSeek`, `handlePlayToggle`, `handleRateChange`, `handleStepFrame`, `handleVideoError`, `handleTrimChange`, `handleTimeUpdate`)
- `InspectorPanel` (memo'd sub-component) — identical
- `TimerDisplay` (memo'd sub-component) — identical
- Error early-return path — identical
- `handleExport` API logic — identical
- Video URL fallback chain — identical
- Keyboard shortcuts — identical

## Reference Files Analyzed

| File | Role |
|---|---|
| `editor.tsx` | Main layout orchestrator — root, header, sidebars, canvas, timeline |
| `header.tsx` | 3-column grid header with menu, project name, export |
| `canvas-panel.tsx` | Canvas wrapper — flex-1 min-h-0 (matched for video area) |

## File

`web/src/components/VideoStudioEditor.jsx`
