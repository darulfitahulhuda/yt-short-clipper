"""
Clipping page for video clipping workflow
"""

import re
import customtkinter as ctk
from utils.logger import get_error_log_path

# Canonical clip processing pipeline, in execution order.
# (step_id, icon, display label, [status keywords])
CLIPPING_STEPS = [
    ("download",  "⬇️", "Downloading section",    ["downloading video section", "downloading section"]),
    ("cut",       "✂️", "Cutting & re-encoding",   ["cutting video", "re-encoding video", "re-encoding pre-cut"]),
    ("portrait",  "📱", "Portrait (9:16)",         ["converting to portrait"]),
    ("hook",      "🎤", "Adding hook",             ["adding hook"]),
    ("captions",  "💬", "Adding captions",         ["adding captions"]),
    ("watermark", "💧", "Adding watermark",        ["adding watermark"]),
]

# State colors
_STEP_COLORS = {
    "pending": {"fg": "#6b6b6b", "indicator": "○", "weight": "normal"},
    "active":  {"fg": "#3b82f6", "indicator": "●", "weight": "bold"},
    "done":    {"fg": "#27ae60", "indicator": "✓", "weight": "normal"},
}


class ClippingPage(ctk.CTkFrame):
    """Clipping page - shows progress during video clipping"""
    
    def __init__(self, parent, on_cancel_callback, on_back_callback, on_open_output_callback, on_browse_callback, on_seo_callback=None):
        super().__init__(parent)
        self.on_cancel = on_cancel_callback
        self.on_back = on_back_callback
        self.on_open_output = on_open_output_callback
        self.on_browse = on_browse_callback
        self.on_seo = on_seo_callback
        
        self.create_ui()
    
    def open_github(self):
        """Open GitHub repository"""
        import webbrowser
        webbrowser.open("https://github.com/jipraks/yt-short-clipper")
    
    def open_discord(self):
        """Open Discord server"""
        import webbrowser
        webbrowser.open("https://s.id/ytsdiscord")
    
    def show_page(self, page_name: str):
        """Navigate to another page"""
        pass
    
    def create_ui(self):
        """Create the clipping page UI"""
        from components.page_layout import PageHeader, PageFooter
        
        self.configure(fg_color=("#1a1a1a", "#0a0a0a"))
        
        # Header
        header = PageHeader(self, self, show_nav_buttons=False, show_back_button=True, page_title="✂️ Clipping Videos")
        header.pack(fill="x", padx=20, pady=(15, 10))
        
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        
        # Progress section
        progress_frame = ctk.CTkFrame(main, fg_color=("gray90", "gray17"))
        progress_frame.pack(fill="x", padx=15, pady=15)
        
        ctk.CTkLabel(progress_frame, text="Clipping Progress", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=15, pady=(12, 8))
        
        # Progress info
        info_frame = ctk.CTkFrame(progress_frame, fg_color="transparent")
        info_frame.pack(fill="x", padx=15, pady=(0, 12))
        
        # Current clip info
        self.current_clip_label = ctk.CTkLabel(info_frame, text="Preparing...", 
            font=ctk.CTkFont(size=14, weight="bold"))
        self.current_clip_label.pack(anchor="w", pady=(0, 5))
        
        # Progress bar
        self.progress_bar = ctk.CTkProgressBar(info_frame, height=20)
        self.progress_bar.pack(fill="x", pady=(0, 5))
        self.progress_bar.set(0)
        
        # Progress text (X of Y clips)
        self.progress_text = ctk.CTkLabel(info_frame, text="0 / 0 clips processed", 
            font=ctk.CTkFont(size=11), text_color="gray")
        self.progress_text.pack(anchor="w")
        
        # Processing steps section (per-clip pipeline tracker)
        steps_outer = ctk.CTkFrame(main, fg_color=("gray90", "gray17"))
        steps_outer.pack(fill="x", padx=15, pady=(0, 15))
        
        ctk.CTkLabel(steps_outer, text="Processing Steps", 
            font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=15, pady=(12, 6))
        
        self.steps_frame = ctk.CTkFrame(steps_outer, fg_color="transparent")
        self.steps_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        self.step_rows = {}
        for sid, icon, label, _ in CLIPPING_STEPS:
            row = ctk.CTkFrame(self.steps_frame, fg_color="transparent")
            row.pack(fill="x", pady=2)
            
            indicator = ctk.CTkLabel(row, text="○", width=22,
                font=ctk.CTkFont(size=14), text_color=_STEP_COLORS["pending"]["fg"])
            indicator.pack(side="left", padx=(6, 4))
            
            name_lbl = ctk.CTkLabel(row, text=f"{icon}  {label}", anchor="w",
                font=ctk.CTkFont(size=12), text_color=_STEP_COLORS["pending"]["fg"])
            name_lbl.pack(side="left", fill="x", expand=True)
            
            pct_lbl = ctk.CTkLabel(row, text="", width=52, anchor="e",
                font=ctk.CTkFont(size=11), text_color="#9aa0a6")
            pct_lbl.pack(side="right", padx=(6, 8))
            
            self.step_rows[sid] = {
                "indicator": indicator,
                "name": name_lbl,
                "pct": pct_lbl,
            }
        
        self._active_clip_idx = 0
        self._set_all_steps_state("pending")
        
        # Current status
        self.status_frame = ctk.CTkFrame(main)
        self.status_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        self.status_label = ctk.CTkLabel(self.status_frame, text="Initializing...", 
            font=ctk.CTkFont(size=12), wraplength=480)
        self.status_label.pack(pady=12)
        
        # Buttons
        btn_frame = ctk.CTkFrame(main, fg_color="transparent")
        btn_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        row1 = ctk.CTkFrame(btn_frame, fg_color="transparent")
        row1.pack(fill="x", pady=(0, 5))
        
        self.cancel_btn = ctk.CTkButton(row1, text="❌ Cancel", height=45, fg_color="#c0392b", 
            hover_color="#e74c3c", command=self.on_cancel)
        self.cancel_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        
        self.back_btn = ctk.CTkButton(row1, text="← Back", height=45, state="disabled", command=self.on_back)
        self.back_btn.pack(side="left", fill="x", expand=True, padx=(5, 0))
        
        row2 = ctk.CTkFrame(btn_frame, fg_color="transparent")
        row2.pack(fill="x")
        
        self.open_btn = ctk.CTkButton(row2, text="📂 Open Output", height=45, state="disabled", command=self.on_open_output)
        self.open_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        
        self.seo_btn = ctk.CTkButton(row2, text="📝 SEO Metadata", height=45, state="disabled",
            fg_color="#8e44ad", hover_color="#9b59b6", command=self._on_seo)
        self.seo_btn.pack(side="left", fill="x", expand=True, padx=(5, 5))
        
        self.results_btn = ctk.CTkButton(row2, text="📂 Browse Sessions", height=45, state="disabled", 
            fg_color="#27ae60", hover_color="#2ecc71", command=self.on_browse)
        self.results_btn.pack(side="left", fill="x", expand=True, padx=(5, 0))
        
        # Footer
        footer = PageFooter(self, self)
        footer.pack(fill="x", padx=20, pady=(10, 15), side="bottom")
    
    def reset_ui(self):
        """Reset UI for new clipping"""
        self.progress_bar.set(0)
        self.current_clip_label.configure(text="Preparing...")
        self.progress_text.configure(text="0 / 0 clips processed")
        self.status_label.configure(text="Initializing...")
        self.cancel_btn.configure(state="normal")
        self.open_btn.configure(state="disabled")
        self.back_btn.configure(state="disabled")
        self.results_btn.configure(state="disabled")
        self.seo_btn.configure(state="disabled")
        self._active_clip_idx = 0
        self._set_all_steps_state("pending")
    
    # ----- Step tracker -----
    def _set_step_state(self, sid: str, state: str, pct=None):
        row = self.step_rows.get(sid)
        if not row:
            return
        col = _STEP_COLORS.get(state, _STEP_COLORS["pending"])
        row["indicator"].configure(text=col["indicator"], text_color=col["fg"])
        row["name"].configure(text_color=col["fg"],
            font=ctk.CTkFont(size=12, weight=col["weight"]))
        row["pct"].configure(text=f"{pct}%" if (state == "active" and pct is not None) else "")
    
    def _set_all_steps_state(self, state: str):
        for sid, *_ in CLIPPING_STEPS:
            self._set_step_state(sid, state)
    
    def _set_active_step(self, matched_id: str, pct=None):
        """Mark all steps before matched as done, matched active, after pending."""
        found = False
        for sid, *_ in CLIPPING_STEPS:
            if sid == matched_id:
                self._set_step_state(sid, "active", pct)
                found = True
            elif not found:
                self._set_step_state(sid, "done")
            else:
                self._set_step_state(sid, "pending")
    
    def _finalize_steps(self):
        self._set_all_steps_state("done")
    
    def _update_steps_from_status(self, status: str):
        if not status:
            return
        lower = status.lower()
        
        # Detect clip index → reset on new clip
        m = re.search(r"clip\s+(\d+)\s*/\s*\d+\s*:", lower)
        if m:
            idx = int(m.group(1))
            if idx != self._active_clip_idx:
                self._active_clip_idx = idx
                self._set_all_steps_state("pending")
        
        # Extract percentage
        pct = None
        pm = re.search(r"\((\d+)%\)", status)
        if pm:
            pct = int(pm.group(1))
        
        # Match a pipeline step
        matched_id = None
        for sid, _icon, _label, kws in CLIPPING_STEPS:
            if any(kw in lower for kw in kws):
                matched_id = sid
                break
        if matched_id:
            self._set_active_step(matched_id, pct)
            return
        
        # Completion cues
        if "cleaning up" in lower or "complete" in lower or "all clips" in lower:
            self._finalize_steps()
    
    def update_progress(self, current: int, total: int, clip_title: str = ""):
        """Update progress bar and text"""
        if total > 0:
            progress = current / total
            self.progress_bar.set(progress)
        
        self.progress_text.configure(text=f"{current} / {total} clips processed")
        
        if clip_title:
            self.current_clip_label.configure(text=f"Processing: {clip_title[:50]}")
    
    def update_status(self, msg: str):
        """Update status label"""
        self.status_label.configure(text=msg)
        self._update_steps_from_status(msg)
    
    def on_complete(self):
        """Called when clipping completes successfully"""
        self.status_label.configure(text="✅ All clips created successfully!")
        self._finalize_steps()
        self.cancel_btn.configure(state="disabled")
        self.open_btn.configure(state="normal")
        self.back_btn.configure(state="normal")
        self.results_btn.configure(state="normal")
        self.seo_btn.configure(state="normal")
        self.current_clip_label.configure(text="✓ Complete")
    
    def on_cancelled(self):
        """Called when clipping is cancelled"""
        self.status_label.configure(text="⚠️ Cancelled by user")
        self.cancel_btn.configure(state="disabled")
        self.back_btn.configure(state="normal")
        self.current_clip_label.configure(text="⚠ Cancelled")
    
    def on_error(self, error: str):
        """Called when clipping encounters an error"""
        error_log = get_error_log_path()
        
        if error_log:
            error_msg = f"❌ {error}\n\n📄 Error details saved to:\n{error_log}"
        else:
            error_msg = f"❌ {error}"
        
        self.status_label.configure(text=error_msg)
        self.cancel_btn.configure(state="disabled")
        self.back_btn.configure(state="normal")
        self.current_clip_label.configure(text="✗ Failed")

    def _on_seo(self):
        """Open SEO metadata dialog"""
        if self.on_seo:
            self.on_seo()
