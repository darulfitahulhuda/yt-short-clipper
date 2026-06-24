"""
Manual Clip Page - User manually defines clip time ranges (no AI)
"""

import customtkinter as ctk
from tkinter import messagebox


def _time_to_seconds(ts: str):
    """Convert a timestamp string (HH:MM:SS or MM:SS or SS) to seconds.
    Returns None if the value is invalid."""
    ts = ts.strip()
    if not ts:
        return None
    parts = ts.split(":")
    try:
        parts = [float(p) for p in parts]
    except ValueError:
        return None
    if len(parts) == 3:
        h, m, s = parts
    elif len(parts) == 2:
        h, m, s = 0, parts[0], parts[1]
    elif len(parts) == 1:
        h, m, s = 0, 0, parts[0]
    else:
        return None
    if m < 0 or s < 0 or h < 0 or s >= 60 or m >= 60:
        return None
    return h * 3600 + m * 60 + s


def _seconds_to_timestamp(total_seconds: float) -> str:
    """Convert seconds to HH:MM:SS,mmm format (used by the processing pipeline)."""
    total_seconds = max(0, total_seconds)
    h = int(total_seconds // 3600)
    m = int((total_seconds % 3600) // 60)
    s = total_seconds - h * 3600 - m * 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


class ClipRow(ctk.CTkFrame):
    """A single manual clip input row. Responsive 2-line layout that fits narrow screens."""

    def __init__(self, parent, index: int, on_remove_callback):
        super().__init__(parent, fg_color=("gray85", "gray20"), corner_radius=8)
        self.on_remove = on_remove_callback
        self._index_label = None

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="x", padx=12, pady=8)

        # --- Line 1: badge + Start + End + remove ---
        top_row = ctk.CTkFrame(content, fg_color="transparent")
        top_row.pack(fill="x", pady=(0, 6))

        self._index_label = ctk.CTkLabel(
            top_row, text=f"#{index}", width=28,
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#3B8ED0", "#1F6AA5"))
        self._index_label.pack(side="left", padx=(0, 8))

        # Start time (grows to share space)
        start_col = ctk.CTkFrame(top_row, fg_color="transparent")
        start_col.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkLabel(start_col, text="Start (HH:MM:SS)",
                     font=ctk.CTkFont(size=9), text_color="gray").pack(anchor="w")
        self.start_entry = ctk.CTkEntry(start_col, height=30,
                                        fg_color=("#1a1a1a", "#0a0a0a"),
                                        border_width=1, border_color=("#3a3a3a", "#2a2a2a"),
                                        justify="center")
        self.start_entry.pack(fill="x")

        # End time (grows to share space)
        end_col = ctk.CTkFrame(top_row, fg_color="transparent")
        end_col.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkLabel(end_col, text="End (HH:MM:SS)",
                     font=ctk.CTkFont(size=9), text_color="gray").pack(anchor="w")
        self.end_entry = ctk.CTkEntry(end_col, height=30,
                                      fg_color=("#1a1a1a", "#0a0a0a"),
                                      border_width=1, border_color=("#3a3a3a", "#2a2a2a"),
                                      justify="center")
        self.end_entry.pack(fill="x")

        # Remove button (fixed)
        ctk.CTkButton(top_row, text="✕", width=36, height=30,
                      fg_color=("#c0392b", "#7d1f15"), hover_color=("#e74c3c", "#9b2a1f"),
                      font=ctk.CTkFont(size=13, weight="bold"),
                      command=lambda: self.on_remove(self)).pack(side="right")

        # --- Line 2: Title (full width) ---
        ctk.CTkLabel(content, text="Title (optional)",
                     font=ctk.CTkFont(size=9), text_color="gray").pack(anchor="w")
        self.title_entry = ctk.CTkEntry(content, height=30,
                                        fg_color=("#1a1a1a", "#0a0a0a"),
                                        border_width=1, border_color=("#3a3a3a", "#2a2a2a"),
                                        placeholder_text="Clip title...")
        self.title_entry.pack(fill="x")

    def set_index(self, index: int):
        """Update the badge index number."""
        self._index_label.configure(text=f"#{index}")


class ManualClipPage(ctk.CTkFrame):
    """Page for manually defining clip time ranges without AI.
    Fully scrollable and responsive: a fixed header on top, a single scrollable
    content area containing the URL field, clip rows, enhancements and actions,
    and a fixed footer at the bottom."""

    def __init__(self, parent, on_back_callback, on_process_callback):
        super().__init__(parent)
        self.on_back = on_back_callback
        self.on_process = on_process_callback

        self.clip_rows = []
        self.url_var = ctk.StringVar()

        self.create_ui()

    def create_ui(self):
        self.configure(fg_color=("#1a1a1a", "#0a0a0a"))

        # ===== Fixed header =====
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill="x", padx=20, pady=(15, 8))

        left_header = ctk.CTkFrame(header_frame, fg_color="transparent")
        left_header.pack(side="left")

        ctk.CTkButton(left_header, text="←", width=40, fg_color="transparent",
                      hover_color=("gray75", "gray25"), command=self.on_back).pack(side="left")
        ctk.CTkLabel(left_header, text="Manual Clip Mode",
                     font=ctk.CTkFont(size=22, weight="bold")).pack(side="left", padx=10)

        # ===== Single scrollable content area =====
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=20, pady=(0, 8))

        body = self.scroll  # all content lives inside the scroll area

        # Instructions
        ctk.CTkLabel(body,
                     text="Define your own clip time ranges. Format: HH:MM:SS, MM:SS, or SS. "
                          "Captions & hooks still use AI.",
                     font=ctk.CTkFont(size=12), text_color="gray",
                     wraplength=680, anchor="w", justify="left").pack(fill="x", pady=(0, 8))

        # URL input card
        url_frame = ctk.CTkFrame(body, fg_color=("#2b2b2b", "#1a1a1a"), corner_radius=8)
        url_frame.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(url_frame, text="YouTube URL", font=ctk.CTkFont(size=11, weight="bold"),
                     anchor="w").pack(fill="x", padx=12, pady=(10, 3))

        self.url_entry = ctk.CTkEntry(url_frame, textvariable=self.url_var, height=34,
                                      placeholder_text="Paste YouTube link...",
                                      border_width=1, border_color=("#3a3a3a", "#2a2a2a"),
                                      fg_color=("#1a1a1a", "#0a0a0a"))
        self.url_entry.pack(fill="x", padx=12, pady=(0, 10))

        # Clip rows section header
        clips_header = ctk.CTkFrame(body, fg_color="transparent")
        clips_header.pack(fill="x", pady=(2, 4))
        ctk.CTkLabel(clips_header, text="Clip Time Ranges",
                     font=ctk.CTkFont(size=11, weight="bold"), anchor="w").pack(side="left")

        # Container for clip rows (inside scroll)
        self.list_frame = ctk.CTkFrame(body, fg_color="transparent")
        self.list_frame.pack(fill="x")

        # Add Clip button (inside scroll)
        self.add_btn = ctk.CTkButton(body, text="+ Add Clip", height=36,
                                     fg_color=("#3a3a3a", "#2a2a2a"), hover_color=("#4a4a4a", "#3a3a3a"),
                                     font=ctk.CTkFont(size=11), command=self.add_clip_row)
        self.add_btn.pack(fill="x", pady=(8, 12))

        # Enhancement options card
        options_frame = ctk.CTkFrame(body, fg_color=("#2b2b2b", "#1a1a1a"), corner_radius=8)
        options_frame.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(options_frame, text="Enhancements",
                     font=ctk.CTkFont(size=11, weight="bold"), anchor="w").pack(fill="x", padx=12, pady=(10, 5))

        captions_row = ctk.CTkFrame(options_frame, fg_color="transparent")
        captions_row.pack(fill="x", padx=12, pady=(0, 3))
        ctk.CTkLabel(captions_row, text="💬 Add Captions",
                     font=ctk.CTkFont(size=10), anchor="w").pack(side="left")
        self.caption_var = ctk.BooleanVar(value=False)
        self.caption_switch = ctk.CTkSwitch(captions_row, text="OFF", variable=self.caption_var,
                                            width=36, height=18, command=self._update_caption_text)
        self.caption_switch.pack(side="right")

        hook_row = ctk.CTkFrame(options_frame, fg_color="transparent")
        hook_row.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkLabel(hook_row, text="🪝 Add Hook Text",
                     font=ctk.CTkFont(size=10), anchor="w").pack(side="left")
        self.hook_var = ctk.BooleanVar(value=False)
        self.hook_switch = ctk.CTkSwitch(hook_row, text="OFF", variable=self.hook_var,
                                         width=36, height=18, command=self._update_hook_text)
        self.hook_switch.pack(side="right")

        # Process button (inside scroll, so it scrolls into view)
        self.process_btn = ctk.CTkButton(body, text="🎬 Process Manual Clips", height=45,
                                         font=ctk.CTkFont(size=14, weight="bold"),
                                         command=self.process_clips,
                                         fg_color=("#3B8ED0", "#1F6AA5"),
                                         hover_color=("#2E7AB8", "#16527D"))
        self.process_btn.pack(fill="x", pady=(0, 10))

        # ===== Fixed footer =====
        from components.page_layout import PageFooter
        footer = PageFooter(self, self)
        footer.pack(fill="x", padx=20, pady=(0, 15))

        # Seed with one empty row
        self.add_clip_row()

    def set_url(self, url: str):
        """Pre-fill the URL field (e.g., from the home page)."""
        self.url_var.set(url or "")

    def add_clip_row(self):
        """Add a new empty clip input row."""
        index = len(self.clip_rows) + 1
        row = ClipRow(self.list_frame, index, self.remove_clip_row)
        row.pack(fill="x", pady=5, padx=2)
        self.clip_rows.append(row)

        # Auto-scroll to the newly added row (after layout update)
        try:
            self.after(50, self._scroll_to_bottom)
        except Exception:
            pass

    def _scroll_to_bottom(self):
        """Scroll the content area to the bottom."""
        try:
            self.scroll._parent_canvas.yview_moveto(1.0)
        except Exception:
            pass

    def remove_clip_row(self, row: ClipRow):
        """Remove a clip row and re-number the rest."""
        if len(self.clip_rows) <= 1:
            messagebox.showinfo("Info", "You need at least one clip.")
            return
        row.destroy()
        self.clip_rows.remove(row)
        for i, r in enumerate(self.clip_rows, 1):
            r.set_index(i)

    def _collect_clips(self):
        """Validate and collect clip definitions from the rows.
        Returns (clips, error_message)."""
        url = self.url_var.get().strip()
        if not url:
            return None, "Please enter a YouTube URL."

        clips = []
        for i, row in enumerate(self.clip_rows, 1):
            start_raw = row.start_entry.get().strip()
            end_raw = row.end_entry.get().strip()
            title = row.title_entry.get().strip()

            if not start_raw and not end_raw and not title:
                continue  # skip fully empty rows

            start_sec = _time_to_seconds(start_raw)
            end_sec = _time_to_seconds(end_raw)

            if start_sec is None:
                return None, f"Clip #{i}: Invalid start time '{start_raw}'. Use HH:MM:SS, MM:SS, or SS."
            if end_sec is None:
                return None, f"Clip #{i}: Invalid end time '{end_raw}'. Use HH:MM:SS, MM:SS, or SS."
            if end_sec <= start_sec:
                return None, f"Clip #{i}: End time must be greater than start time."
            if end_sec - start_sec < 3:
                return None, f"Clip #{i}: Clip is too short (minimum 3 seconds)."
            if end_sec - start_sec > 600:
                return None, f"Clip #{i}: Clip is too long (maximum 10 minutes)."

            duration = end_sec - start_sec
            clips.append({
                "start_time": _seconds_to_timestamp(start_sec),
                "end_time": _seconds_to_timestamp(end_sec),
                "duration_seconds": duration,
                "title": title or f"Clip {i}",
                "hook_text": title or f"Clip {i}",
                "description": f"Manual clip {start_raw} → {end_raw}",
                "virality_score": 0,
            })

        if not clips:
            return None, "Please add at least one valid clip time range."
        return clips, None

    def process_clips(self):
        """Validate inputs and start processing."""
        clips, error = self._collect_clips()
        if error:
            messagebox.showwarning("Invalid Input", error)
            return

        add_captions = self.caption_var.get()
        add_hook = self.hook_var.get()

        enhancements = []
        if add_captions:
            enhancements.append("Captions")
        if add_hook:
            enhancements.append("Hook Text")
        enhancement_text = " + ".join(enhancements) if enhancements else "No enhancements"

        url = self.url_var.get().strip()
        if not messagebox.askyesno(
            "Confirm Processing",
            f"Process {len(clips)} manual clip{'s' if len(clips) > 1 else ''}?\n\n"
            f"Enhancements: {enhancement_text}\n\n"
            "Video sections will be downloaded individually for each clip."
        ):
            return

        self.on_process(url, clips, add_captions, add_hook)

    def _update_caption_text(self):
        self.caption_switch.configure(text="ON" if self.caption_var.get() else "OFF")

    def _update_hook_text(self):
        self.hook_switch.configure(text="ON" if self.hook_var.get() else "OFF")

    def show_page(self, page_name: str):
        pass

    def open_github(self):
        import webbrowser
        webbrowser.open("https://github.com/jipraks/yt-short-clipper")

    def open_discord(self):
        import webbrowser
        webbrowser.open("https://s.id/ytsdiscord")
