"""
Advanced Tools Page — consolidates the High-Impact roadmap features into one hub:

  • Batch / Playlist Processing (Feature #1)
  • Multi-Clip Composition      (Feature #5)
  • B-Roll / Emoji Injector     (Feature #3)
  • Viral Ranking & Hashtags    (Features #2 & #4 are auto-integrated; quick info)

Heavy work runs in background threads; UI updates happen via `app.after(0, ...)`.
"""

import threading
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, filedialog

import customtkinter as ctk


class AdvancedToolsPage(ctk.CTkFrame):
    """Hub page exposing the advanced tools."""

    def __init__(self, parent, app, on_back_callback):
        super().__init__(parent)
        self.app = app
        self.on_back = on_back_callback

        self.batch_videos = []          # extracted playlist videos
        self.compile_clip_vars = []     # checkbox vars for compilation
        self.compile_clip_paths = []    # parallel paths
        self.broll_selected_path = None

        self.configure(fg_color=("#1a1a1a", "#0a0a0a"))
        self._build_ui()

    # ==================================================================
    # Layout
    # ==================================================================
    def _build_ui(self):
        from components.page_layout import PageFooter

        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(15, 10))

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left")
        ctk.CTkButton(left, text="←", width=40, fg_color="transparent",
                      hover_color=("gray75", "gray25"), command=self.on_back).pack(side="left")
        ctk.CTkLabel(left, text="🧰 Advanced Tools",
                     font=ctk.CTkFont(size=22, weight="bold")).pack(side="left", padx=10)

        ctk.CTkLabel(self, text="High-impact features to boost quantity & quality of your shorts",
                     font=ctk.CTkFont(size=12), text_color="gray").pack(anchor="w", padx=20)

        # Tab selector
        self.tabs = ctk.CTkFrame(self, fg_color="transparent")
        self.tabs.pack(fill="x", padx=20, pady=(10, 6))
        self.tab_buttons = {}
        self.tab_frames = {}
        for key, label in [("batch", "📦 Batch"), ("compose", "🎬 Compose"), ("broll", "🖼️ B-Roll"), ("info", "ℹ️ Auto")]:
            btn = ctk.CTkButton(self.tabs, text=label, width=110, height=30,
                                font=ctk.CTkFont(size=11),
                                fg_color=("#3a3a3a", "#2a2a2a"),
                                hover_color=("#4a4a4a", "#3a3a3a"),
                                command=lambda k=key: self._show_tab(k))
            btn.pack(side="left", padx=3)
            self.tab_buttons[key] = btn

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(fill="both", expand=True, padx=20, pady=(0, 6))

        self._build_batch_tab()
        self._build_compose_tab()
        self._build_broll_tab()
        self._build_info_tab()

        self._show_tab("batch")

        footer = PageFooter(self, self.app)
        footer.pack(fill="x", padx=20, pady=(6, 12))

    def _show_tab(self, key):
        for k, frame in self.tab_frames.items():
            frame.pack_forget()
        self.tab_frames[key].pack(fill="both", expand=True)
        # Highlight active
        for k, btn in self.tab_buttons.items():
            btn.configure(fg_color=("#3B8ED0", "#1F6AA5") if k == key else ("#3a3a3a", "#2a2a2a"))

    # ==================================================================
    # Tab: Batch
    # ==================================================================
    def _build_batch_tab(self):
        frame = ctk.CTkFrame(self.content, fg_color=("gray88", "gray18"), corner_radius=10)
        self.tab_frames["batch"] = frame

        ctk.CTkLabel(frame, text="📦 Batch / Playlist Processing",
                     font=ctk.CTkFont(size=15, weight="bold"), anchor="w").pack(fill="x", padx=15, pady=(12, 4))
        ctk.CTkLabel(frame,
                     text="Paste a YouTube playlist, channel, or video URL. Each video is processed "
                          "into clips automatically and grouped in a batch folder.",
                     font=ctk.CTkFont(size=11), text_color="gray", anchor="w",
                     wraplength=700, justify="left").pack(fill="x", padx=15, pady=(0, 8))

        url_row = ctk.CTkFrame(frame, fg_color="transparent")
        url_row.pack(fill="x", padx=15, pady=(0, 6))
        self.batch_url = ctk.StringVar()
        ctk.CTkEntry(url_row, textvariable=self.batch_url, height=36,
                     placeholder_text="https://www.youtube.com/playlist?list=... or video URL").pack(
                     side="left", fill="x", expand=True, padx=(0, 6))
        self.batch_list_btn = ctk.CTkButton(url_row, text="📋 List Videos", width=120, height=36,
                                            command=self._batch_list)
        self.batch_list_btn.pack(side="left")

        opts = ctk.CTkFrame(frame, fg_color="transparent")
        opts.pack(fill="x", padx=15, pady=(0, 6))
        ctk.CTkLabel(opts, text="Clips per video:", font=ctk.CTkFont(size=11)).pack(side="left")
        self.batch_clips = ctk.IntVar(value=3)
        ctk.CTkOptionMenu(opts, variable=self.batch_clips, values=[str(i) for i in range(1, 6)],
                          width=70, height=30).pack(side="left", padx=(6, 16))
        ctk.CTkLabel(opts, text="Max videos:", font=ctk.CTkFont(size=11)).pack(side="left")
        self.batch_max = ctk.IntVar(value=10)
        ctk.CTkOptionMenu(opts, variable=self.batch_max, values=[str(i) for i in (5, 10, 15, 20, 30)],
                          width=70, height=30).pack(side="left", padx=(6, 16))

        self.batch_summary = ctk.CTkLabel(frame, text="", font=ctk.CTkFont(size=11),
                                          text_color="#9b59b6", anchor="w")
        self.batch_summary.pack(fill="x", padx=15, pady=(2, 4))

        self.batch_list_box = ctk.CTkTextbox(frame, height=120, fg_color=("#1a1a1a", "#0a0a0a"),
                                             border_width=1, border_color=("#3a3a3a", "#2a2a2a"),
                                             font=ctk.CTkFont(size=10))
        self.batch_list_box.pack(fill="x", padx=15, pady=(0, 6))

        self.batch_progress = ctk.CTkProgressBar(frame, height=14)
        self.batch_progress.set(0)
        self.batch_progress.pack(fill="x", padx=15, pady=(0, 4))

        self.batch_status = ctk.CTkLabel(frame, text="Ready.", font=ctk.CTkFont(size=10),
                                         text_color="gray", anchor="w")
        self.batch_status.pack(fill="x", padx=15, pady=(0, 8))

        self.batch_start_btn = ctk.CTkButton(frame, text="🚀 Start Batch Processing", height=42,
                                             font=ctk.CTkFont(size=13, weight="bold"),
                                             fg_color=("#27ae60", "#1e8449"),
                                             hover_color=("#2ecc71", "#27ae60"),
                                             command=self._batch_start, state="disabled")
        self.batch_start_btn.pack(fill="x", padx=15, pady=(0, 14))

    def _batch_log(self, msg):
        self.app.after(0, lambda: self.batch_status.configure(text=msg))

    def _batch_list(self):
        url = self.batch_url.get().strip()
        if not url:
            messagebox.showwarning("No URL", "Paste a playlist or video URL first.", parent=self)
            return
        self.batch_list_btn.configure(state="disabled", text="Listing...")
        self.batch_summary.configure(text="Extracting playlist...")

        def work():
            try:
                from batch_processor import BatchProcessor
                from utils.helpers import get_ytdlp_path
                bp = BatchProcessor(
                    ytdlp_path=get_ytdlp_path(),
                    output_dir=self._output_dir(),
                    log_callback=self._batch_log,
                )
                videos = bp.extract_videos(url, max_videos=int(self.batch_max.get()))
                est = bp.estimate(videos, num_clips_per_video=int(self.batch_clips.get()))
                self.batch_videos = videos
                self.app.after(0, lambda: self._batch_render_list(videos, est))
            except Exception as e:
                self.app.after(0, lambda: self._batch_list_error(str(e)))

        threading.Thread(target=work, daemon=True).start()

    def _batch_render_list(self, videos, est):
        self.batch_list_btn.configure(state="normal", text="📋 List Videos")
        self.batch_list_box.delete("1.0", "end")
        for i, v in enumerate(videos, 1):
            dur = f"{v['duration']:.0f}s" if v.get("duration") else "?"
            self.batch_list_box.insert("end", f"{i:02d}. [{dur}] {v['title']}\n    {v['url']}\n")
        mins = est["estimated_seconds"] // 60
        secs = est["estimated_seconds"] % 60
        self.batch_summary.configure(
            text=f"✓ {est['videos']} videos · ~{est['total_clips']} clips · "
                 f"~{mins}m{secs:02d}s · est. ${est['estimated_cost_usd']:.2f}"
        )
        self.batch_start_btn.configure(state="normal" if videos else "disabled")

    def _batch_list_error(self, err):
        self.batch_list_btn.configure(state="normal", text="📋 List Videos")
        self.batch_summary.configure(text="")
        messagebox.showerror("Batch Error", f"Failed to list videos:\n\n{err}", parent=self)

    def _batch_start(self):
        if not self.batch_videos:
            return
        if not messagebox.askyesno(
            "Confirm Batch",
            f"Process {len(self.batch_videos)} videos into "
            f"{int(self.batch_clips.get())} clips each?\n\nThis runs the full pipeline per video.",
            parent=self,
        ):
            return

        self.batch_start_btn.configure(state="disabled", text="Processing...")
        self.batch_progress.set(0)
        videos = list(self.batch_videos)
        num_clips = int(self.batch_clips.get())

        def work():
            try:
                self._run_batch(videos, num_clips)
                self.app.after(0, lambda: self._batch_done(True, None))
            except Exception as e:
                self.app.after(0, lambda: self._batch_done(False, str(e)))

        threading.Thread(target=work, daemon=True).start()

    def _run_batch(self, videos, num_clips):
        from batch_processor import BatchProcessor
        from clipper_core import AutoClipperCore
        from utils.helpers import get_ffmpeg_path, get_ytdlp_path

        cfg = self.app.config
        ai_providers = cfg.get("ai_providers", {})

        def core_factory(video_out_dir):
            from openai import OpenAI
            core = AutoClipperCore(
                client=self.app.client,
                ffmpeg_path=get_ffmpeg_path(),
                ytdlp_path=get_ytdlp_path(),
                output_dir=video_out_dir,
                model=cfg.get("model", "gpt-4.1"),
                tts_model=cfg.get("tts_model", "tts-1"),
                temperature=cfg.get("temperature", 1.0),
                system_prompt=cfg.get("system_prompt"),
                watermark_settings=cfg.get("watermark", {"enabled": False}),
                credit_watermark_settings=cfg.get("credit_watermark", {"enabled": False}),
                hook_style_settings=cfg.get("hook_style", {}),
                face_tracking_mode=cfg.get("face_tracking_mode", "opencv"),
                mediapipe_settings=cfg.get("mediapipe_settings", {}),
                ai_providers=ai_providers,
                subtitle_language="id",
                log_callback=lambda m: self.app.after(0, lambda: self.batch_status.configure(text=m[:120])),
                progress_callback=lambda s, p: None,
                token_callback=lambda *a: None,
                cancel_check=lambda: False,
            )
            gpu = cfg.get("gpu_acceleration", {})
            if gpu.get("enabled"):
                core.enable_gpu_acceleration(True)
            self.app._apply_advanced_tools(core)
            return core

        bp = BatchProcessor(
            ytdlp_path=get_ytdlp_path(),
            output_dir=self._output_dir(),
            log_callback=self._batch_log,
            progress_callback=lambda s, p: self.app.after(0, lambda: self.batch_progress.set(p)),
            status_callback=lambda d: None,
        )
        self._batch_manifest = bp.process_batch(videos, num_clips, core_factory)

    def _batch_done(self, ok, err):
        self.batch_start_btn.configure(state="normal", text="🚀 Start Batch Processing")
        self.batch_progress.set(1.0)
        if ok:
            m = getattr(self, "_batch_manifest", {})
            messagebox.showinfo(
                "Batch Complete",
                f"Processed {m.get('processed', 0)} videos.\n"
                f"Succeeded: {m.get('succeeded', 0)} · Failed: {m.get('failed', 0)}",
                parent=self,
            )
        else:
            messagebox.showerror("Batch Error", f"Batch failed:\n\n{err}", parent=self)

    # ==================================================================
    # Tab: Compose
    # ==================================================================
    def _build_compose_tab(self):
        frame = ctk.CTkFrame(self.content, fg_color=("gray88", "gray18"), corner_radius=10)
        self.tab_frames["compose"] = frame

        ctk.CTkLabel(frame, text="🎬 Multi-Clip Composition",
                     font=ctk.CTkFont(size=15, weight="bold"), anchor="w").pack(fill="x", padx=15, pady=(12, 4))
        ctk.CTkLabel(frame,
                     text="Stitch selected finished clips into one 'best of' compilation with transitions.",
                     font=ctk.CTkFont(size=11), text_color="gray", anchor="w",
                     wraplength=700, justify="left").pack(fill="x", padx=15, pady=(0, 8))

        btns = ctk.CTkFrame(frame, fg_color="transparent")
        btns.pack(fill="x", padx=15, pady=(0, 6))
        ctk.CTkButton(btns, text="🔄 Load Clips from Output", height=34,
                      command=self._compose_load).pack(side="left", padx=(0, 6))
        ctk.CTkButton(btns, text="✓ Select All", height=34, width=110,
                      fg_color=("#3a3a3a", "#2a2a2a"), command=self._compose_select_all).pack(side="left", padx=4)

        self.compose_list = ctk.CTkScrollableFrame(frame, height=180)
        self.compose_list.pack(fill="both", expand=True, padx=15, pady=(0, 6))

        opts = ctk.CTkFrame(frame, fg_color="transparent")
        opts.pack(fill="x", padx=15, pady=(0, 6))
        ctk.CTkLabel(opts, text="Transition:", font=ctk.CTkFont(size=11)).pack(side="left")
        self.compose_transition = ctk.StringVar(value="fade")
        ctk.CTkOptionMenu(opts, variable=self.compose_transition,
                          values=["fade", "slideleft", "wipeup", "circleopen", "none"],
                          width=120, height=30).pack(side="left", padx=(6, 16))
        ctk.CTkLabel(opts, text="Title card:", font=ctk.CTkFont(size=11)).pack(side="left")
        self.compose_title_var = ctk.BooleanVar(value=False)
        ctk.CTkSwitch(opts, text="", variable=self.compose_title_var, width=36, height=18).pack(side="left", padx=6)
        self.compose_title_text = ctk.StringVar(value="Best Moments")
        ctk.CTkEntry(opts, textvariable=self.compose_title_text, width=160, height=28).pack(side="left", padx=4)

        self.compose_progress = ctk.CTkProgressBar(frame, height=12)
        self.compose_progress.set(0)
        self.compose_progress.pack(fill="x", padx=15, pady=(0, 4))
        self.compose_status = ctk.CTkLabel(frame, text="Load clips to begin.", font=ctk.CTkFont(size=10),
                                           text_color="gray", anchor="w")
        self.compose_status.pack(fill="x", padx=15, pady=(0, 8))

        self.compose_btn = ctk.CTkButton(frame, text="🎬 Compose Compilation", height=42,
                                         font=ctk.CTkFont(size=13, weight="bold"),
                                         fg_color=("#8E44AD", "#6C3483"),
                                         hover_color=("#9B59B6", "#7D3C98"),
                                         command=self._compose_start, state="disabled")
        self.compose_btn.pack(fill="x", padx=15, pady=(0, 14))

    def _compose_load(self):
        out_dir = Path(self._output_dir())
        clips = []
        if out_dir.exists():
            for master in sorted(out_dir.rglob("master.mp4")):
                title = master.parent.name
                data_file = master.parent / "data.json"
                if data_file.exists():
                    try:
                        import json
                        with open(data_file, "r", encoding="utf-8") as f:
                            d = json.load(f)
                        title = d.get("title", title)
                    except Exception:
                        pass
                clips.append((str(master), title))

        for w in self.compose_list.winfo_children():
            w.destroy()
        self.compile_clip_vars = []
        self.compile_clip_paths = []

        if not clips:
            ctk.CTkLabel(self.compose_list, text="No finished clips found in output folder.",
                         text_color="gray").pack(pady=20)
            self.compose_btn.configure(state="disabled")
            return

        for path, title in clips:
            var = ctk.BooleanVar(value=True)
            row = ctk.CTkFrame(self.compose_list, fg_color="transparent")
            row.pack(fill="x", pady=2)
            ctk.CTkCheckBox(row, text=title[:60], variable=var, font=ctk.CTkFont(size=11)).pack(side="left")
            self.compile_clip_vars.append(var)
            self.compile_clip_paths.append(path)

        self.compose_status.configure(text=f"Loaded {len(clips)} clips. Select which to include.")
        self.compose_btn.configure(state="normal")

    def _compose_select_all(self):
        for v in self.compile_clip_vars:
            v.set(True)

    def _compose_start(self):
        selected = [p for v, p in zip(self.compile_clip_vars, self.compile_clip_paths) if v.get()]
        if len(selected) < 1:
            messagebox.showwarning("No clips", "Select at least one clip.", parent=self)
            return
        if not messagebox.askyesno("Confirm", f"Compose {len(selected)} clips into one compilation?",
                                   parent=self):
            return

        self.compose_btn.configure(state="disabled", text="Composing...")
        self.compose_progress.set(0)
        transition = self.compose_transition.get()
        include_card = self.compose_title_var.get()
        title_text = self.compose_title_text.get().strip()
        out_dir = Path(self._output_dir()) / "compilations"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = str(out_dir / f"compilation_{datetime.now().strftime('%Y%m%d-%H%M%S')}.mp4")

        def work():
            try:
                from clip_composer import ClipComposer
                from utils.helpers import get_ffmpeg_path
                composer = ClipComposer(
                    ffmpeg_path=get_ffmpeg_path(),
                    log_callback=lambda m: self.app.after(
                        0, lambda: self.compose_status.configure(text=m[:120])),
                    progress_callback=lambda p: self.app.after(0, lambda: self.compose_progress.set(p)),
                )
                composer.compose(selected, out_path, transition=transition,
                                 include_title_card=include_card, title_text=title_text)
                self.app.after(0, lambda: self._compose_done(True, out_path, None))
            except Exception as e:
                self.app.after(0, lambda: self._compose_done(False, None, str(e)))

        threading.Thread(target=work, daemon=True).start()

    def _compose_done(self, ok, out_path, err):
        self.compose_btn.configure(state="normal", text="🎬 Compose Compilation")
        if ok:
            self.compose_progress.set(1.0)
            self.compose_status.configure(text=f"✅ Saved: {Path(out_path).name}")
            messagebox.showinfo("Composition Complete", f"Saved to:\n{out_path}", parent=self)
        else:
            messagebox.showerror("Composition Error", f"Failed:\n\n{err}", parent=self)

    # ==================================================================
    # Tab: B-Roll / Emoji
    # ==================================================================
    def _build_broll_tab(self):
        frame = ctk.CTkFrame(self.content, fg_color=("gray88", "gray18"), corner_radius=10)
        self.tab_frames["broll"] = frame

        ctk.CTkLabel(frame, text="🖼️ B-Roll / Emoji Injector",
                     font=ctk.CTkFont(size=15, weight="bold"), anchor="w").pack(fill="x", padx=15, pady=(12, 4))
        ctk.CTkLabel(frame,
                     text="Detect keyword moments in a clip and overlay emoji (always) and optional "
                          "stock images (needs Pexels API key in config).",
                     font=ctk.CTkFont(size=11), text_color="gray", anchor="w",
                     wraplength=700, justify="left").pack(fill="x", padx=15, pady=(0, 8))

        sel = ctk.CTkFrame(frame, fg_color="transparent")
        sel.pack(fill="x", padx=15, pady=(0, 6))
        self.broll_path_label = ctk.CTkLabel(sel, text="No clip selected", anchor="w",
                                             font=ctk.CTkFont(size=11), text_color="gray")
        self.broll_path_label.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(sel, text="📂 Pick Clip", width=120, height=34,
                      command=self._broll_pick).pack(side="left")

        self.broll_progress = ctk.CTkProgressBar(frame, height=12)
        self.broll_progress.set(0)
        self.broll_progress.pack(fill="x", padx=15, pady=(0, 4))
        self.broll_status = ctk.CTkLabel(frame, text="Pick a finished clip to inject overlays.",
                                         font=ctk.CTkFont(size=10), text_color="gray", anchor="w")
        self.broll_status.pack(fill="x", padx=15, pady=(0, 8))

        self.broll_btn = ctk.CTkButton(frame, text="🎯 Inject Emoji / B-Roll", height=42,
                                       font=ctk.CTkFont(size=13, weight="bold"),
                                       fg_color=("#E67E22", "#CA6F1E"),
                                       hover_color=("#F39C12", "#D35400"),
                                       command=self._broll_start, state="disabled")
        self.broll_btn.pack(fill="x", padx=15, pady=(0, 14))

    def _broll_pick(self):
        path = filedialog.askopenfilename(
            title="Select a finished clip",
            filetypes=[("Video files", "*.mp4"), ("All files", "*.*")],
            initialdir=str(Path(self._output_dir())),
        )
        if path:
            self.broll_selected_path = path
            self.broll_path_label.configure(text=Path(path).name, text_color="white")
            self.broll_btn.configure(state="normal")

    def _broll_start(self):
        if not self.broll_selected_path:
            return
        src = self.broll_selected_path
        p = Path(src)
        out_path = str(p.with_name(f"{p.stem}_broll{p.suffix}"))

        self.broll_btn.configure(state="disabled", text="Injecting...")
        self.broll_progress.set(0)

        def work():
            try:
                from broll_injector import BrollInjector
                from utils.helpers import get_ffmpeg_path
                cfg = self.app.config
                bcfg = cfg.get("advanced_tools", {}).get("broll", {})
                client = self._caption_client()

                injector = BrollInjector(
                    ffmpeg_path=get_ffmpeg_path(),
                    pexels_api_key=bcfg.get("pexels_api_key", ""),
                    giphy_api_key=bcfg.get("giphy_api_key", ""),
                    emoji_overlay=bcfg.get("emoji_overlay", True),
                    max_inserts=bcfg.get("max_inserts", 5),
                    position_y=bcfg.get("position_y", 0.35),
                    log_callback=lambda m: self.app.after(
                        0, lambda: self.broll_status.configure(text=m[:120])),
                    progress_callback=lambda pr: self.app.after(0, lambda: self.broll_progress.set(pr)),
                )
                ok = injector.inject(src, out_path, client=client,
                                     whisper_model=self._whisper_model())
                self.app.after(0, lambda: self._broll_done(ok, out_path, None))
            except Exception as e:
                self.app.after(0, lambda: self._broll_done(False, None, str(e)))

        threading.Thread(target=work, daemon=True).start()

    def _broll_done(self, ok, out_path, err):
        self.broll_btn.configure(state="normal", text="🎯 Inject Emoji / B-Roll")
        if ok:
            self.broll_progress.set(1.0)
            self.broll_status.configure(text=f"✅ Saved: {Path(out_path).name}")
            messagebox.showinfo("B-Roll Complete", f"Saved to:\n{out_path}", parent=self)
        else:
            messagebox.showerror("B-Roll Error", f"Failed:\n\n{err}", parent=self)

    # ==================================================================
    # Tab: Info (auto-integrated features)
    # ==================================================================
    def _build_info_tab(self):
        frame = ctk.CTkScrollableFrame(self.content, fg_color=("gray88", "gray18"), corner_radius=10)
        self.tab_frames["info"] = frame

        self._info_card(frame, "🏆 Viral Scoring & Ranking",
                        "Highlights are now ranked best-first by AI virality score plus a transparent "
                        "0-100 heuristic (emotion, conflict, curiosity). You'll see a tier badge on each "
                        "highlight in the selection screen.",
                        "Automatic — enabled in Settings → Advanced Tools.")

        self._info_card(frame, "#️⃣ Trending Hashtag Research",
                        "The SEO Metadata dialog now has a '#️⃣ Trending' button that researches "
                        "platform-aware, niche-detected hashtags and merges them with your existing tags.",
                        "Open any clip → SEO Metadata → #️⃣ Trending.")

    def _info_card(self, parent, title, body, action):
        card = ctk.CTkFrame(parent, fg_color=("#2b2b2b", "#1a1a1a"), corner_radius=8)
        card.pack(fill="x", padx=10, pady=6)
        ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=13, weight="bold"),
                     anchor="w").pack(fill="x", padx=12, pady=(10, 2))
        ctk.CTkLabel(card, text=body, font=ctk.CTkFont(size=11), text_color="#cccccc",
                     anchor="w", wraplength=660, justify="left").pack(fill="x", padx=12, pady=(0, 4))
        ctk.CTkLabel(card, text=f"→ {action}", font=ctk.CTkFont(size=10), text_color="#9b59b6",
                     anchor="w").pack(fill="x", padx=12, pady=(0, 10))

    # ==================================================================
    # Helpers
    # ==================================================================
    def _output_dir(self) -> str:
        return self.app.config.get("output_dir", str(Path.cwd() / "output"))

    def _caption_client(self):
        try:
            from openai import OpenAI
            cfg = self.app.config.get("ai_providers", {}).get("caption_maker", {})
            key = cfg.get("api_key", "").strip()
            if not key:
                return None
            return OpenAI(api_key=key, base_url=cfg.get("base_url", "https://api.openai.com/v1"),
                          timeout=600.0)
        except Exception:
            return None

    def _whisper_model(self) -> str:
        return self.app.config.get("ai_providers", {}).get("caption_maker", {}).get("model", "whisper-1")

    # Footer compatibility
    def show_page(self, name):
        self.app.show_page(name)

    def open_github(self):
        import webbrowser
        webbrowser.open("https://github.com/jipraks/yt-short-clipper")

    def open_discord(self):
        import webbrowser
        webbrowser.open("https://s.id/ytsdiscord")
