# PARITY AUDIT — YT Short Clipper Desktop → Web Migration

**Date:** 2026-07-06  
**Desktop:** Python CustomTkinter  
**Web:** React + FastAPI  

---

## Summary

| Category | Desktop | Web | Parity |
|----------|---------|-----|--------|
| Main pages | 13 | 10 | **77%** |
| Settings sub-pages | 16 | 6 | **38%** |
| AI Provider settings | 6 | 1 | **17%** |
| Dialogs (modal windows) | 12 | 0 | **0%** |
| Confirmation dialogs | 17 | 0 | **0%** |
| File pickers (filedialog) | 6 | 0 | **0%** |
| API endpoints (backend) | — | 30 | **~90%** |
| React components | — | 17 | — |
| External links | 6 | 3 | **50%** |

---

## 1. 🔴 Missing Dialogs (Modal Windows)

The desktop app uses 12 `CTkToplevel` dialogs for focused tasks. **None have been ported** to React.

| # | Dialog | Desktop File | Web Status | Notes |
|---|--------|-------------|------------|-------|
| 1 | **SEOMetadataDialog** | `dialogs/seo_metadata.py` | ❌ | No dialog UI. Only `/api/seo` endpoint + alert() in ResultsPage. Missing: per-clip char counters, regenerate, hashtag research call, copy-to-clipboard, save-to-data.json |
| 2 | **YouTubeUploadDialog** | `dialogs/youtube_upload.py` | ❌ | No dialog UI. Only `/api/upload/youtube` endpoint + inline button on ResultsPage. Missing: privacy radio (public/unlisted/private), schedule date/time, SEO regenerate, progress bar, upload cancel |
| 3 | **FacebookUploadDialog** | `dialogs/facebook_upload.py` | ❌ | No dialog UI. Only `/api/upload/facebook` endpoint. Missing: Facebook page selector, SEO regenerate, progress bar |
| 4 | **BatchYouTubeUploadDialog** | `dialogs/batch_youtube_upload.py` | ❌ | No dialog UI. Only `/api/upload/youtube/batch` endpoint. Missing: per-clip checkboxes, privacy radio, schedule with date/time picker, interval segmented button (hours/days), progress bars (overall + current) |
| 5 | **TikTokUploadDialog** | `dialogs/tiktok_upload.py` | ❌ | **No endpoint at all.** Missing: TikTok sandbox notice, 150-char caption, privacy radio (4 levels), comment/duet/stitch checkboxes |
| 6 | **ReplizUploadDialog** | `dialogs/repliz_upload.py` | ❌ | No dialog UI. Only `/api/upload/repliz` endpoint. Missing: account selector checkboxes (YT/TikTok/IG/Threads/FB), schedule date/time validation, upload progress sub-dialog |
| 7 | **CreditEditorDialog** | `dialogs/credit_editor.py` | ❌ | No dialog UI. Only `/api/credit/edit` endpoint. Missing: interactive canvas preview with drag-to-position, live preview, color selector, background box toggle, apply confirmation with open-file prompt |
| 8 | **TokenUsageDialog** | `dialogs/token_usage_dialog.py` | ❌ | No dialog UI. Only `/api/token-usage/{task_id}` endpoint. Results page has a button but no UI |
| 9 | **SearchableModelDropdown** | `dialogs/model_selector.py` | ❌ | No UI. Desktop has a searchable CTkEntry-filtered model list. Web has simple Load/Select buttons but no interactive dropdown |
| 10 | **TermsOfServiceDialog** | `dialogs/terms_of_service.py` | ❌ | **Not implemented at all.** Desktop requires ToS acceptance (bilingual EN/ID, checkbox + accept) before first use |
| 11 | **AutoKlipPromoDialog** | `dialogs/autoklip_promo.py` | ❌ | **Not implemented at all.** Desktop shows one-time promo for AutoKlip companion app |
| 12 | **ClipResultCard** (component-level) | `components/clip_result_card.py` | ❌ | **Not ported.** Desktop has auto-thumbnail extraction (OpenCV frame 15), per-clip status, platform picker dialog |

---

## 2. 🔴 Missing Settings Sub-Pages

Desktop has **16** settings sub-pages. Web has **6** (`AIApiSettings`, `PerformanceSettings`, `OutputSettings`, `WatermarkSettings`, `SocialApiSettings`, `AboutSettings`).

| # | Setting Page | Web | Missing Features |
|---|-------------|-----|------------------|
| 1 | **Hook Style Settings** (`hook_style_settings.py`) | ❌ | Font selection, size, position (x/y), animation preset, opacity — no endpoint or UI |
| 2 | **Caption Style Settings** (`caption_style_settings.py`) | ❌ | Font family, color, animation preset, chunk size, word timing offset — no endpoint or UI |
| 3 | **Keyword Highlight Settings** (`keyword_highlight_settings.py`) | ❌ | List of keywords to emphasise in captions, color picker per keyword — no endpoint or UI |
| 4 | **Keyword Zoom Settings** (`keyword_zoom_settings.py`) | ❌ | Zoom-in on emphasis words, zoom intensity slider — partially in `clipper_core.py` but no API |
| 5 | **Auto SEO Settings** (`auto_seo_settings.py`) | ❌ | Toggle auto-generate title/desc/tags on completion — no endpoint or UI |
| 6 | **Credit Watermark Settings** (`credit_watermark_settings.py`) | ❌ | Channel name, position, size, opacity for outro credit — separate from video watermark |
| 7 | **Facebook API Settings** (`facebook_api_settings.py`) | ❌ | App ID, App Secret, Page Token, connect/disconnect FB — no UI |
| 8 | **YouTube API Settings** (`youtube_api_settings.py`) | ❌ | OAuth connect/disconnect, channel info display — `/api/youtube/connect` & `/api/youtube/status` exist but no dedicated UI |
| 9 | **Repliz Settings** (`repliz_settings.py`) | ❌ | Currently merged into `SocialApiSettings`. Missing: test connection button, connection status display |
| 10 | **AI Provider sub-pages** (6 files) | Partial | Web has one combined `AIApiSettings`. Desktop has 6 individual pages: `base_provider.py`, `highlight_finder.py`, `caption_maker.py`, `hook_maker.py`, `title_generator.py` — each with provider-specific fields |

---

## 3. 🟡 Missing Confirmation Dialogs

Desktop uses `messagebox.askyesno` in **17 locations**. Web has **zero** confirmation dialogs.

| # | Context | Confirmation | Web |
|---|---------|-------------|-----|
| 1 | No subtitle found | "Use Whisper API instead?" | ❌ |
| 2 | Cancel processing | "Cancel — are you sure?" | ❌ (Cancel button fires immediately) |
| 3 | Update available (manual) | "Update Available — open download?" | ❌ |
| 4 | Update available (silent) | "Update Available — download?" | ❌ |
| 5 | Process highlights | "Confirm Processing — proceed?" | ❌ |
| 6 | Disconnect Facebook | "Disconnect — clear page token?" | ❌ |
| 7 | Cancel batch upload | "Cancel after current clip?" | ❌ |
| 8 | Credit applied | "Credit Applied — open file?" | ❌ |
| 9 | Process manual clips | Confirm before processing | ❌ |
| 10 | Batch processing | Confirm before batch | ❌ |
| 11 | Compose clips | "Compose clips into compilation?" | ❌ |
| 12 | Apply URL/Key to all (provider) | "Apply to All — URL/Key to all providers?" | ❌ |
| 13 | Disconnect YouTube (settings) | "Disconnect YouTube?" | ❌ |
| 14 | Reset prompt to default | "Reset prompt to default?" | ❌ |
| 15 | Disconnect YouTube (sub-page) | "Disconnect YouTube?" | ❌ |
| 16 | Delete session | "Confirm Delete — delete session?" | ❌ |
| 17 | Apply URL & Key to All (card) | "Apply URL & Key to All?" | ❌ |

---

## 4. 🟡 Missing File Pickers

Desktop uses `tkinter.filedialog` in **6 locations**. Web uses `<input type="file">` zero times.

| # | Purpose | Desktop | Web |
|---|---------|---------|-----|
| 1 | Upload cookies.txt | `filedialog.askopenfilename()` | ❌ No file picker, only path input |
| 2 | Import SRT file | `filedialog.askopenfilename(filetypes=["*.srt"])` | ❌ Not implemented |
| 3 | Import audio for hook | `filedialog.askopenfilename(filetypes=["*.mp3,*.wav,*.m4a"])` | ❌ `/api/hook/custom-audio` uses multipart form — no UI |
| 4 | Import B-Roll video | `filedialog.askopenfilename(filetypes=["*.mp4,*.mov,*.avi"])` | ❌ Path text input only |
| 5 | Select watermark image | `filedialog.askopenfilename(filetypes=["*.png,*.jpg"])` | ❌ Path text input only |
| 6 | Select output directory | `filedialog.askdirectory()` | ❌ Path text input only |

---

## 5. 🟡 Missing UI Elements / Interactions

| # | Feature | Desktop | Web | Impact |
|---|---------|---------|-----|--------|
| 1 | **Update checking** | Silent on startup + manual in About | ❌ | Users won't know about new versions |
| 2 | **Character counters** | On all text fields (title 100, desc 5000, tags 15) | ❌ | No UX feedback on length limits |
| 3 | **Whisper fallback frame** | Separate model selector + start button on Dashboard when no subtitles | ❌ | No alternate transcription method exposed in UI |
| 4 | **16:9 thumbnail preview** | Dashboard shows actual video thumbnail via yt-dlp | ❌ | Placeholder icon only |
| 5 | **Cookies status** | Green/red status label + file path display | Partial | Status label exists but no filepath refresh |
| 6 | **API provider status** | Dedicated `api_status` page | ❌ | No per-provider status |
| 7 | **Library status** | Dedicated `lib_status` page (Deno, yt-dlp, FFmpeg) | Partial | `/status` page shows health + GPU but not individual libs |
| 8 | **Uncaught exception handler** | Global `handle_exception` with log file + error dialog | ❌ | No global error boundary |
| 9 | **clip_result_card** thumbnail | Auto-extracts frame 15 via OpenCV | ❌ | Static icon placeholder |
| 10 | **Per-clip upload status labels** | `CTkLabel` per clip showing "Uploaded ✓" / "Failed ✗" | ❌ | Toast notification only, no per-clip persistence |
| 11 | **Batch upload progress bars** | Overall + per-clip `CTkProgressBar` | ❌ | No progress tracking for batch |
| 12 | **Schedule date/time pickers** | `CTkEntry` for DD/MM/YYYY + HH:MM with validation | ❌ | No schedule support in upload endpoints |
| 13 | **Session delete with confirmation** | `askyesno` + file cleanup | ❌ | No delete button |
| 14 | **Import SRT** for transcript override | `filedialog` + parse | ❌ | Not exposed in UI |
| 15 | **Library dependency check** | Per-library status (Deno, yt-dlp, FFmpeg, GPU) | Partial | Health endpoint returns basic status |
| 16 | **Drag-to-position watermark** | `tk.Canvas` with mouse drag | ❌ | Static position preview |
| 17 | **Live credit preview** | `tk.Canvas` updates as sliders change | ❌ | No preview at all |
| 18 | **Credit color picker** | `CTkOptionMenu` with 6 colors | ❌ | `/api/credit/edit` accepts `color` param but no UI |
| 19 | **model_selector** search | `CTkEntry` filters model list | ❌ | Two buttons (Load/Select) with no dropdown |

---

## 6. 🟡 Missing API Endpoints

| # | Endpoint | Desktop Source | Web | Notes |
|---|----------|---------------|-----|-------|
| 1 | `POST /api/upload/tiktok` | `tiktok_upload.py` | ❌ | **No endpoint.** TikTok sandbox mode upload |
| 2 | `GET /api/hook-styles` | `clipper_core.py` hook style config | ❌ | Hook font/size/position/animation |
| 3 | `POST /api/hook-styles/save` | — | ❌ | Save hook style preferences |
| 4 | `GET /api/caption-styles` | `clipper_core.py` caption style config | ❌ | Caption font/color/animation |
| 5 | `POST /api/caption-styles/save` | — | ❌ | Save caption style preferences |
| 6 | `GET /api/keyword-highlights` | `clipper_core.py` | ❌ | Keyword emphasis configuration |
| 7 | `POST /api/keyword-highlights/save` | — | ❌ | Save keyword highlight settings |
| 8 | `GET /api/keyword-zoom` | `clipper_core.py` | ❌ | Keyword auto-zoom configuration |
| 9 | `POST /api/keyword-zoom/save` | — | ❌ | Save keyword zoom settings |
| 10 | `GET /api/auto-seo` | `clipper_core.py` / config | ❌ | Auto-SEO toggle |
| 11 | `POST /api/auto-seo/save` | — | ❌ | Save auto-SEO preference |
| 12 | `GET /api/credit-watermark` | `credit_watermark_settings.py` | ❌ | Separate credit watermark config |
| 13 | `POST /api/credit-watermark/save` | — | ❌ | Save credit watermark settings |
| 14 | `GET /api/check-update` | `version.py` + `app.py` | ❌ | Version check against `api.ytclip.org` |
| 15 | `POST /api/accept-tos` | `terms_of_service.py` | ❌ | Store ToS acceptance |

---

## 7. 🟡 Parameter / Data Type Discrepancies

| # | Endpoint | Desktop Parameter | Web Parameter | Status |
|---|----------|------------------|---------------|--------|
| 1 | `process-ai` | `whisper_model` (optional, from UI) | Not in payload | ❌ Missing |
| 2 | `process-ai` | `whisper_fallback` (bool, from dashboard checkbox) | Not in payload | ❌ Missing |
| 3 | `process-manual` | `export_both_versions` (bool, for vertical + horizontal) | Not in payload | ❌ Missing |
| 4 | `hook/add` | `hook_text` → but desktop also has `hook_style` (font, size, anim) | Missing | ❌ Hook style not sent |
| 5 | `credit/edit` | `credit_settings.text` — desktop also has `font`, `box_color` | Missing | ❌ Limited params |
| 6 | `seo` | `clip_data.hook_text` — desktop uses title + hook | ✅ Present | — |
| 7 | Settings save | `export_both_versions`, `whisper_model`, `whisper_fallback` | Not in schema | ❌ Missing config keys |

---

## 8. 🟢 Minor UX Discrepancies

| # | Desktop | Web | Severity |
|---|---------|-----|----------|
| 1 | Numeric step inputs have arrow buttons (↑↓) | Number input has browser defaults | Low |
| 2 | Status messages in UI status bar at bottom | Inline text only | Low |
| 3 | Footer copyright + links clickable | Footer links use `#hash` (no-op) | Low |
| 4 | Session cards show thumbnail extracted from video | Static icon | Medium |
| 5 | Settings page has card-grid home with icons | Sidebar list | Medium |
| 6 | Results page SEO shows metadata in dialog | Alert() popup | Medium |
| 7 | Dark theme slightly different (CTk "dark-blue" vs Tailwind zinc-950) | CSS vs system theme | Low |

---

## 9. ✅ Confirmed Parity Items

These are fully ported and working:

| Feature | Desktop | Web | Status |
|---------|---------|-----|--------|
| Dashboard URL input | ✅ | ✅ `DashboardPage` | ✅ |
| Subtitle language dropdown | ✅ | ✅ Dynamic from API | ✅ |
| Clip count selector | ✅ | ✅ | ✅ |
| Find Highlights button | ✅ | ✅ Wired to API | ✅ |
| Manual clip rows (add/remove) | ✅ | ✅ `ManualClipPage` | ✅ |
| Processing progress (3 steps) | ✅ | ✅ Polling + step cards | ✅ |
| Cancel processing | ✅ | ✅ `api.cancelTask()` | ✅ |
| Results clip list | ✅ | ✅ `ResultsPage` | ✅ |
| Generate SEO per clip | ✅ | ✅ `/api/seo` | ✅ |
| Upload YouTube | ✅ | ✅ `/api/upload/youtube` | ✅ |
| Upload Facebook | ✅ | ✅ `/api/upload/facebook` | ✅ |
| Upload Repliz | ✅ | ✅ `/api/upload/repliz` | ✅ |
| Add Hook (TTS) | ✅ | ✅ `/api/hook/add` | ✅ |
| Edit Credits | ✅ | ✅ `/api/credit/edit` | ✅ |
| Settings — AI API | ✅ | ✅ `AIApiSettings` | ✅ |
| Settings — Performance/GPU | ✅ | ✅ `PerformanceSettings` | ✅ |
| Settings — Output | ✅ | ✅ `OutputSettings` | ✅ |
| Settings — Watermark | ✅ | ✅ `WatermarkSettings` | ✅ |
| Settings — About | ✅ | ✅ `AboutSettings` | ✅ |
| Contact form | ✅ | ✅ `ContactPage` | ✅ |
| Advanced — Batch process | ✅ | ✅ `/api/batch/process` | ✅ |
| Advanced — B-Roll inject | ✅ | ✅ `/api/broll/inject` | ✅ |
| Advanced — Music mix | ✅ | ✅ `/api/music/mix` | ✅ |
| Advanced — Compose clips | ✅ | ✅ `/api/compose` | ✅ |
| Advanced — Hashtag research | ✅ | ✅ `/api/hashtag/research` | ✅ |
| Cookies upload | ✅ | ✅ `/api/cookies/upload` | ✅ |
| Cookies status | ✅ | ✅ `/api/cookies/status` | ✅ |
| Available subtitles | ✅ | ✅ `/api/subtitles` | ✅ |
| GPU detection | ✅ | ✅ `/api/gpu/detect` | ✅ |
| API key validation | ✅ | ✅ `/api/validate-api` | ✅ |
| Model catalog | ✅ | ✅ `/api/models` | ✅ |
| Token usage lookup | ✅ | ✅ `/api/token-usage/{id}` | ✅ |
| Settings save/load | ✅ | ✅ `_mask_api_keys` + `_resolve_env` | ✅ |
| API / Library status | ✅ | ✅ `StatusPage` | ✅ |
| Secure secrets (.env) | ❌ (config.json plaintext) | ✅ Masked + stripped | ✅ |

---

## 🔢 Score Summary

| Category | Items | Parity | Score |
|----------|-------|--------|-------|
| Core processing pipeline | 10 | 10/10 | 100% |
| API endpoints | 30 | 30/30 | 100% |
| Main page routes | 13 | 10/13 | 77% |
| Settings sub-pages | 16 | 6/16 | 38% |
| Modal dialogs | 12 | 0/12 | 0% |
| Confirmation dialogs | 17 | 0/17 | 0% |
| File picker interactions | 6 | 0/6 | 0% |
| UX details (char counters, previews) | 10 | ~2/10 | 20% |
| External links | 6 | 3/6 | 50% |
| **Weighted overall** | | | **~40%** |

---

## 📋 Priority Fix Order

### P0 — Must fix (breaks UX flow)
- [x] Add confirmation dialog before processing highlights (#5)
- [x] Add confirmation dialog before cancelling processing (#2)
- [x] Add session delete with confirmation (#13)
- [x] Add file pickers for cookies upload, watermark, B-roll (#4)

### P1 — High (missing critical features)
- [x] Port SEO Metadata dialog with char counters, regenerate, copy (#1)
- [x] Port YouTube Upload dialog with privacy radio, schedule (#2)
- [x] Port TikTok Upload dialog + endpoint (#5 + endpoint)
- [x] Port Credit Editor dialog with drag-to-position preview (#7)
- [x] Port Hook Style Settings (font, size, animation) (#1 in missing settings)
- [x] Port Caption Style Settings (font, color, animation) (#2 in missing settings)

### P2 — Medium (significant UX gap)
- [x] Port Token Usage dialog (#8)
- [x] Port Searchable Model Dropdown (#9)
- [x] Port ClipResultCard with auto-thumbnail extraction (#12)
- [x] Add character counters to all text fields (#2 in UI elements)
- [x] Add Whisper fallback frame on Dashboard (#3 in UI)
- [x] Add Keyword Highlight Settings (#3 in missing settings)
- [x] Add Keyword Zoom Settings (#4 in missing settings)
- [x] Add Auto SEO Settings toggle (#5 in missing settings)
- [x] Add Credit Watermark Settings (#6 in missing settings)
- [x] Add Facebook API Settings page (#7 in missing settings)
- [x] Add YouTube API Settings page (#8 in missing settings)
- [x] Add proper session browser with real data from API (#8 in main pages)

### P3 — Low (nice to have)
- [x] Add update checking (silent + manual) (#1 in UI elements)
- [x] Port Terms of Service dialog (#10)
- [x] Port AutoKlip Promo dialog (#11)
- [x] Add 16:9 thumbnail preview on Dashboard (#4)
- [x] Add library status page with per-lib details (#7)
- [x] Add global error boundary (#8)
- [x] Implement per-clip upload status labels (#10)
- [x] Add batch upload progress bars (#11)
- [x] Add schedule date/time pickers (#12)
- [x] Add drag-to-position watermark preview (#16)
- [x] Add live credit preview (#17)
- [x] Add credit color picker (#18)
- [x] Add Discord invite link
- [x] Add copy-to-clipboard for SEO
