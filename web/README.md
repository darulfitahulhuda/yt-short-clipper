# YT Short Clipper — Frontend

React + Vite + Tailwind CSS web UI.

## Prasyarat

- Node.js 18+
- npm 9+

## Instalasi

```bash
cd web
npm install
```

## Menjalankan (Development)

```bash
npm run dev
```

Buka `http://localhost:5173` di browser. Backend harus jalan di `http://localhost:8000`.

## Build Production

```bash
npm run build
```

Hasil build di folder `dist/`. Bisa di-serve pake static server:

```bash
npx serve dist
```

## Struktur Folder

```
web/src/
├── components/          # Halaman React
│   ├── settings/        # Sub-komponen Settings
│   │   ├── shared.jsx   # Toggle, Input, Slider, Card
│   │   ├── AIApiSettings.jsx
│   │   ├── PerformanceSettings.jsx
│   │   ├── OutputSettings.jsx
│   │   ├── WatermarkSettings.jsx
│   │   ├── SocialApiSettings.jsx
│   │   └── AboutSettings.jsx
│   ├── DashboardPage.jsx
│   ├── HighlightSelectionPage.jsx
│   ├── SettingsPage.jsx
│   ├── ManualClipPage.jsx
│   ├── ProcessingPage.jsx
│   ├── ResultsPage.jsx
│   ├── SessionBrowserPage.jsx
│   ├── ContactPage.jsx
│   ├── StatusPage.jsx
│   └── AdvancedToolsPage.jsx
├── services/
│   └── api.js           # Axios client (backend API calls)
├── App.jsx              # Router
└── main.jsx             # Entry point
```

## Routing

| Path | Component | Deskripsi |
|------|-----------|-----------|
| `/` | DashboardPage | Home — input URL, subtitle, clip count |
| `/select-highlights` | HighlightSelectionPage | Pilih highlight dari AI |
| `/manual-clip` | ManualClipPage | Tentukan time range manual |
| `/processing` | ProcessingPage | Progress processing + polling |
| `/results` | ResultsPage | Hasil clip yang udah jadi |
| `/settings` | SettingsPage | Settings sidebar (6 tab) |
| `/session-browser` | SessionBrowserPage | Browse video hasil proses |
| `/contact` | ContactPage | Form kontak |
| `/status` | StatusPage | Status API + dependencies |
| `/advanced-tools` | AdvancedToolsPage | Coming soon |

## API Config

Backend URL di `src/services/api.js`:

```js
const BASE_URL = 'http://localhost:8000'
```

Ganti sesuai environment production.
