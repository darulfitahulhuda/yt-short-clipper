#!/bin/bash

echo "🚀 Memulai YT Short Clipper Web App..."

echo "🧹 Membersihkan port 8000 dan 5173..."
lsof -ti:8000 | xargs kill -9 2>/dev/null
lsof -ti:5173 | xargs kill -9 2>/dev/null

# 2. Jalankan Backend (FastAPI) di background
echo "🐍 Menyalakan Backend FastAPI..."
source .venv/bin/activate
export YTDLP_PATH="/Users/mac/clip/yt-short-clipper/venv/bin/yt-dlp"
python3 backend/main.py --reload &
BACKEND_PID=$!

# Tunggu backend siap (max 15 detik)
echo "⏳ Menunggu backend siap..."
for i in $(seq 1 15); do
  if curl -s http://localhost:8000/api/health >/dev/null 2>&1; then
    echo "✅ Backend siap!"
    break
  fi
  if [ $i -eq 15 ]; then echo "⚠️ Backend tidak merespon — lanjut tetap"; fi
  sleep 1
done

# 3. Jalankan Frontend (React) di background
echo "⚛️ Menyalakan Frontend React..."
cd web
npm run dev &
FRONTEND_PID=$!

# Tunggu Vite siap (max 15 detik)
echo "⏳ Menunggu frontend siap..."
for i in $(seq 1 15); do
  if curl -s http://localhost:5173 >/dev/null 2>&1; then
    echo "✅ Frontend siap!"
    break
  fi
  if [ $i -eq 15 ]; then echo "⚠️ Frontend tidak merespon — lanjut tetap"; fi
  sleep 1
done

# 4. Buka browser otomatis (Khusus Mac)
echo "🌐 Membuka Browser..."
open http://localhost:5173

echo "✅ Aplikasi berjalan!"
echo "Tekan CTRL + C untuk mematikan kedua server."

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo '🛑 Server dimatikan.'" SIGINT SIGTERM
wait
