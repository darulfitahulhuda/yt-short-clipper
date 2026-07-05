"""
Highlight Selection Page - User selects which highlights to process
"""

import customtkinter as ctk
from pathlib import Path
from tkinter import messagebox


class HighlightSelectionPage(ctk.CTkFrame):
    """Page for selecting highlights to process"""
    
    def __init__(self, parent, on_back_callback, on_process_callback, config=None):
        super().__init__(parent)
        self.on_back = on_back_callback
        self.on_process = on_process_callback
        self.config = config
        
        self.highlights = []
        self.session_dir = None
        self.checkboxes = []
        self.checkbox_vars = []
        self.custom_audio_paths = {}
        self.custom_audio_frames = []
        self.custom_audio_buttons = []
        
        self.create_ui()
    
    def create_ui(self):
        """Create the highlight selection UI"""
        from components.page_layout import PageFooter
        
        # Set background color
        self.configure(fg_color=("#1a1a1a", "#0a0a0a"))
        
        # Header
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill="x", padx=20, pady=(15, 10))
        
        # Back button + title
        left_header = ctk.CTkFrame(header_frame, fg_color="transparent")
        left_header.pack(side="left")
        
        ctk.CTkButton(left_header, text="←", width=40, fg_color="transparent",
            hover_color=("gray75", "gray25"), command=self.on_back).pack(side="left")
        ctk.CTkLabel(left_header, text="Select Highlights", 
            font=ctk.CTkFont(size=22, weight="bold")).pack(side="left", padx=10)
        
        # Instructions
        instructions_frame = ctk.CTkFrame(self, fg_color="transparent")
        instructions_frame.pack(fill="x", padx=20, pady=(0, 5))
        
        ctk.CTkLabel(instructions_frame, text="Select which highlights you want to process into short videos",
            font=ctk.CTkFont(size=12), text_color="gray").pack(anchor="w")
        
        # Virality score legend
        legend_frame = ctk.CTkFrame(instructions_frame, fg_color="transparent")
        legend_frame.pack(anchor="w", pady=(3, 0))
        
        ctk.CTkLabel(legend_frame, text="Virality Score:", 
            font=ctk.CTkFont(size=10), text_color="gray").pack(side="left", padx=(0, 8))
        ctk.CTkLabel(legend_frame, text="🔥 7-10 High", 
            font=ctk.CTkFont(size=9), text_color="#27ae60").pack(side="left", padx=(0, 8))
        ctk.CTkLabel(legend_frame, text="⚡ 5-6 Medium", 
            font=ctk.CTkFont(size=9), text_color="#f39c12").pack(side="left", padx=(0, 8))
        ctk.CTkLabel(legend_frame, text="💫 1-4 Low", 
            font=ctk.CTkFont(size=9), text_color="#e74c3c").pack(side="left")
        
        # Enhancement options (Caption & Hook)
        options_frame = ctk.CTkFrame(self, fg_color=("#2b2b2b", "#1a1a1a"), corner_radius=8)
        options_frame.pack(fill="x", padx=20, pady=(0, 10))
        
        ctk.CTkLabel(options_frame, text="Enhancements", 
            font=ctk.CTkFont(size=11, weight="bold"), anchor="w").pack(fill="x", padx=12, pady=(10, 5))
        
        # Captions toggle
        captions_row = ctk.CTkFrame(options_frame, fg_color="transparent")
        captions_row.pack(fill="x", padx=12, pady=(0, 3))
        
        ctk.CTkLabel(captions_row, text="💬 Add Captions", font=ctk.CTkFont(size=10), 
            anchor="w").pack(side="left")
        
        self.caption_var = ctk.BooleanVar(value=False)
        self.caption_switch = ctk.CTkSwitch(captions_row, text="OFF", variable=self.caption_var, 
            width=36, height=18, command=self.update_caption_switch_text)
        self.caption_switch.pack(side="right")
        
        # Hook toggle
        hook_row = ctk.CTkFrame(options_frame, fg_color="transparent")
        hook_row.pack(fill="x", padx=12, pady=(0, 10))
        
        ctk.CTkLabel(hook_row, text="🪝 Add Hook Text", font=ctk.CTkFont(size=10), 
            anchor="w").pack(side="left")
        
        self.hook_var = ctk.BooleanVar(value=False)
        self.hook_switch = ctk.CTkSwitch(hook_row, text="OFF", variable=self.hook_var, 
            width=36, height=18, command=self.update_hook_switch_text)
        self.hook_switch.pack(side="right")
        
        # Scrollable list of highlights
        self.list_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.list_frame.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        
        # Bottom action buttons
        bottom_frame = ctk.CTkFrame(self, fg_color="transparent")
        bottom_frame.pack(fill="x", padx=20, pady=(0, 10))
        
        # Select all / Deselect all
        select_frame = ctk.CTkFrame(bottom_frame, fg_color="transparent")
        select_frame.pack(fill="x", pady=(0, 10))
        
        ctk.CTkButton(select_frame, text="✓ Select All", height=35,
            fg_color=("#3a3a3a", "#2a2a2a"), hover_color=("#4a4a4a", "#3a3a3a"),
            font=ctk.CTkFont(size=11), command=self.select_all).pack(side="left", fill="x", expand=True, padx=(0, 5))
        
        ctk.CTkButton(select_frame, text="✗ Deselect All", height=35,
            fg_color=("#3a3a3a", "#2a2a2a"), hover_color=("#4a4a4a", "#3a3a3a"),
            font=ctk.CTkFont(size=11), command=self.deselect_all).pack(side="left", fill="x", expand=True, padx=(5, 0))
        
        # Process button
        self.process_btn = ctk.CTkButton(bottom_frame, text="🎬 Process Selected Clips", height=45,
            font=ctk.CTkFont(size=14, weight="bold"), command=self.process_selected,
            fg_color=("#3B8ED0", "#1F6AA5"), hover_color=("#2E7AB8", "#16527D"))
        self.process_btn.pack(fill="x")
        
        # Footer
        footer = PageFooter(self, self)
        footer.pack(fill="x", padx=20, pady=(10, 15))
    
    def set_highlights(self, highlights: list, session_dir):
        """Set highlights data and populate list"""
        self.highlights = highlights
        self.session_dir = session_dir
        self.populate_list()
    
    def populate_list(self):
        """Populate the highlights list"""
        # Clear existing
        for widget in self.list_frame.winfo_children():
            widget.destroy()
        self.checkboxes = []
        self.checkbox_vars = []
        self.custom_audio_paths = {}
        self.custom_audio_frames = []
        self.custom_audio_buttons = []
        
        if not self.highlights:
            ctk.CTkLabel(self.list_frame, text="No highlights found",
                font=ctk.CTkFont(size=13), text_color="gray").pack(pady=30)
            return
        
        # Create list items
        for i, highlight in enumerate(self.highlights):
            # Card frame
            card = ctk.CTkFrame(self.list_frame, fg_color=("gray85", "gray20"), corner_radius=10)
            card.pack(fill="x", pady=5, padx=5)
            
            # Main content
            content = ctk.CTkFrame(card, fg_color="transparent")
            content.pack(fill="x", padx=15, pady=12)
            
            # Top row: Checkbox + Title + Virality Score
            top_row = ctk.CTkFrame(content, fg_color="transparent")
            top_row.pack(fill="x", pady=(0, 5))
            
            # Checkbox
            var = ctk.BooleanVar(value=True)  # Default selected
            checkbox = ctk.CTkCheckBox(top_row, text="", variable=var, width=24, height=24)
            checkbox.pack(side="left", padx=(0, 10))
            self.checkboxes.append(checkbox)
            self.checkbox_vars.append(var)
            
            # Title
            title = highlight.get("title", "Untitled")
            rank = highlight.get("rank")
            rank_prefix = f"#{rank} " if rank else f"#{i+1}. "
            title_label = ctk.CTkLabel(top_row, text=f"{rank_prefix}{title}", 
                font=ctk.CTkFont(size=13, weight="bold"), anchor="w")
            title_label.pack(side="left", fill="x", expand=True)
            
            # Viral tier badge (0-100 heuristic) — High-Impact Feature #2
            tier = highlight.get("viral_tier")
            score100 = highlight.get("viral_score_100")
            if tier and score100 is not None:
                if score100 >= 75:
                    tier_color = "#27ae60"
                elif score100 >= 55:
                    tier_color = "#f39c12"
                elif score100 >= 35:
                    tier_color = "#e67e22"
                else:
                    tier_color = "#7f8c8d"
                ctk.CTkLabel(top_row, text=f"{tier} · {int(score100)}",
                    font=ctk.CTkFont(size=9, weight="bold"), text_color=tier_color).pack(side="right", padx=(8, 0))
            
            # Virality score badge
            virality = highlight.get("virality_score", 0)
            if virality >= 7:
                score_color = "#27ae60"
                score_emoji = "🔥"
            elif virality >= 5:
                score_color = "#f39c12"
                score_emoji = "⚡"
            elif virality > 0:
                score_color = "#e74c3c"
                score_emoji = "💫"
            else:
                score_color = "#95a5a6"
                score_emoji = "❓"
            
            ctk.CTkLabel(top_row, text=f"{score_emoji} {virality}/10",
                font=ctk.CTkFont(size=11, weight="bold"), text_color=score_color).pack(side="right", padx=(10, 0))
            
            # Hook text
            hook_text = highlight.get("hook_text", "")
            if hook_text:
                hook_frame = ctk.CTkFrame(content, fg_color="transparent")
                hook_frame.pack(fill="x", pady=(0, 3))
                ctk.CTkLabel(hook_frame, text=f"🪝 {hook_text}", font=ctk.CTkFont(size=11, weight="bold"),
                    text_color="#FFD700", anchor="w", wraplength=650, justify="left").pack(fill="x")
            
            # Description
            description = highlight.get("description", "")
            if description:
                ctk.CTkLabel(content, text=description, font=ctk.CTkFont(size=11),
                    text_color="gray", anchor="w", wraplength=650, justify="left").pack(fill="x", pady=(0, 5))
            
            # Transcript text (conversation content)
            transcript_text = highlight.get("transcript_text", "")
            if transcript_text:
                transcript_frame = ctk.CTkFrame(content, fg_color=("#222222", "#151515"), corner_radius=6)
                transcript_frame.pack(fill="x", pady=(0, 5))
                
                ctk.CTkLabel(transcript_frame, text="💬 Isi Percakapan:", 
                    font=ctk.CTkFont(size=10, weight="bold"), text_color="#aaaaaa",
                    anchor="w").pack(fill="x", padx=10, pady=(8, 2))
                
                # Truncate long transcripts
                display_text = transcript_text[:300]
                if len(transcript_text) > 300:
                    display_text += "..."
                
                ctk.CTkLabel(transcript_frame, text=display_text, 
                    font=ctk.CTkFont(size=10), text_color="#cccccc",
                    anchor="w", wraplength=630, justify="left").pack(fill="x", padx=10, pady=(0, 8))
            
            # Bottom row: Timestamp + Duration
            bottom_row = ctk.CTkFrame(content, fg_color="transparent")
            bottom_row.pack(fill="x")
            
            # Timestamp and duration
            start_time = highlight.get("start_time", "00:00:00,000")
            end_time = highlight.get("end_time", "00:00:00,000")
            duration = highlight.get("duration_seconds", 0)
            
            # Format timestamps (remove milliseconds for display)
            start_display = start_time.split(',')[0]
            end_display = end_time.split(',')[0]
            
            ctk.CTkLabel(bottom_row, text=f"⏱️ {start_display} → {end_display} ({duration:.0f}s)",
                font=ctk.CTkFont(size=10), text_color="gray", anchor="w").pack(side="left")

            # Custom Hook Audio picker (per highlight)
            custom_frame = ctk.CTkFrame(content, fg_color="transparent")
            custom_frame.pack(fill="x", pady=(5, 0))
            self.custom_audio_frames.append(custom_frame)

            pick_btn = ctk.CTkButton(
                custom_frame, text="🎤 Attach MP3", height=26,
                font=ctk.CTkFont(size=10),
                fg_color="#8e44ad", hover_color="#7d3c98",
                command=lambda idx=i: self._pick_custom_audio(idx),
            )
            pick_btn.pack(side="left", fill="x", expand=True, padx=(0, 4))
            self.custom_audio_buttons.append(pick_btn)

            clear_btn = ctk.CTkButton(
                custom_frame, text="✕", width=24, height=24,
                font=ctk.CTkFont(size=9), fg_color="transparent",
                hover_color=("gray75", "gray30"),
                command=lambda idx=i: self._clear_custom_audio(idx),
            )
            clear_btn.pack(side="right")

            # Store references
            self.custom_audio_paths[i] = None
            self._update_custom_audio_visibility()
    
    def select_all(self):
        """Select all checkboxes"""
        for var in self.checkbox_vars:
            var.set(True)
    
    def deselect_all(self):
        """Deselect all checkboxes"""
        for var in self.checkbox_vars:
            var.set(False)
    
    def process_selected(self):
        """Process selected highlights"""
        # Get selected highlights
        selected = []
        selected_indices = []
        for i, var in enumerate(self.checkbox_vars):
            if var.get():
                selected.append(self.highlights[i])
                selected_indices.append(i)
        
        if not selected:
            messagebox.showwarning("No Selection", "Please select at least one highlight to process")
            return
        
        # Get enhancement options
        add_captions = self.caption_var.get()
        add_hook = self.hook_var.get()
        
        # Confirm with user
        count = len(selected)
        enhancements = []
        if add_captions:
            enhancements.append("Captions")
        if add_hook:
            enhancements.append("Hook Text")
        
        enhancement_text = " + ".join(enhancements) if enhancements else "No enhancements"
        
        if not messagebox.askyesno("Confirm Processing", 
            f"Process {count} selected clip{'s' if count > 1 else ''}?\n\n"
            f"Enhancements: {enhancement_text}\n\n"
            "Video sections will be downloaded individually for each clip."):
            return
        
        # Attach custom audio paths to selected highlights (if hook enabled)
        if add_hook and self._custom_audio_enabled_in_config():
            for idx in selected_indices:
                if idx in self.custom_audio_paths and self.custom_audio_paths[idx]:
                    self.highlights[idx]["custom_audio_path"] = self.custom_audio_paths[idx]

        # Call process callback with selected highlights and options
        self.on_process(selected, add_captions, add_hook)
    
    def _custom_audio_enabled_in_config(self) -> bool:
        """Check if the Custom Hook Audio toggle is enabled in hook_style config."""
        if not self.config:
            return False
        if hasattr(self.config, "config"):
            cfg = self.config.config
        else:
            cfg = self.config
        hook_style = cfg.get("hook_style", {})
        return bool(hook_style.get("custom_audio_enabled", True))

    def _update_custom_audio_visibility(self):
        """Show/hide custom audio picker per highlight based on hook toggle + config."""
        enabled = self.hook_var.get() and self._custom_audio_enabled_in_config()
        for f in self.custom_audio_frames:
            if enabled:
                f.pack(fill="x", pady=(5, 0)) if not f.winfo_ismapped() else None
            else:
                f.pack_forget() if f.winfo_ismapped() else None

    def _pick_custom_audio(self, idx: int):
        """Open file dialog to pick an MP3 file for highlight idx."""
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title=f"Select hook audio for highlight #{idx + 1}",
            filetypes=[("Audio files", "*.mp3 *.wav *.m4a *.ogg"), ("All files", "*.*")]
        )
        if not path:
            return
        if not Path(path).exists():
            from tkinter import messagebox
            messagebox.showerror("Error", "File not found.")
            return
        self.custom_audio_paths[idx] = path
        name = Path(path).name
        self.custom_audio_buttons[idx].configure(
            text=f"📁 {name}", fg_color="#27ae60", hover_color="#2ecc71")

    def _clear_custom_audio(self, idx: int):
        """Remove the selected custom audio file for highlight idx."""
        self.custom_audio_paths[idx] = None
        self.custom_audio_buttons[idx].configure(
            text="🎤 Attach MP3", fg_color="#8e44ad", hover_color="#7d3c98")

    def update_caption_switch_text(self):
        """Update caption switch text based on state"""
        if self.caption_var.get():
            self.caption_switch.configure(text="ON")
        else:
            self.caption_switch.configure(text="OFF")
    
    def update_hook_switch_text(self):
        """Update hook switch text based on state"""
        if self.hook_var.get():
            self.hook_switch.configure(text="ON")
        else:
            self.hook_switch.configure(text="OFF")
        self._update_custom_audio_visibility()
    
    def show_page(self, page_name: str):
        """Navigate to another page (for footer compatibility)"""
        pass
    
    def open_github(self):
        """Open GitHub repository"""
        import webbrowser
        webbrowser.open("https://github.com/jipraks/yt-short-clipper")
    
    def open_discord(self):
        """Open Discord server"""
        import webbrowser
        webbrowser.open("https://s.id/ytsdiscord")
