"""
SEO Metadata Dialog - Generate title, description, and tags for clips
"""

import threading
import json
import customtkinter as ctk
from pathlib import Path
from tkinter import messagebox


class SEOMetadataDialog(ctk.CTkToplevel):
    """Dialog for generating and displaying SEO metadata for processed clips"""

    def __init__(self, parent, clips: list, yt_client, model: str, temperature: float):
        """
        Args:
            parent: Parent widget
            clips: List of clip dicts with 'folder', 'video', 'title', 'hook_text'
            yt_client: OpenAI client for metadata generation
            model: Model name for generation
            temperature: Temperature for generation
        """
        super().__init__(parent)
        self.clips = clips
        self.yt_client = yt_client
        self.model = model
        self.temperature = temperature

        self.title("SEO Metadata Generator")
        self.geometry("700x650")
        self.resizable(True, True)
        self.transient(parent)

        self.configure(fg_color=("#1a1a1a", "#0a0a0a"))

        # Grab focus
        self.grab_set()
        self.focus_force()

        self._build_ui()

        # Auto-generate for the first clip
        if clips:
            self.after(100, lambda: self._generate_for_index(0))

    def _build_ui(self):
        """Build the dialog UI"""
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=15, pady=(15, 10))

        ctk.CTkLabel(header, text="📝 SEO Metadata",
                     font=ctk.CTkFont(size=20, weight="bold")).pack(side="left")

        # Clip selector tabs
        if len(self.clips) > 1:
            tab_frame = ctk.CTkFrame(self, fg_color="transparent")
            tab_frame.pack(fill="x", padx=15, pady=(0, 8))

            for i, clip in enumerate(self.clips):
                short = clip["title"][:18] if clip.get("title") else f"Clip {i+1}"
                btn = ctk.CTkButton(tab_frame, text=short, width=100, height=28,
                                    font=ctk.CTkFont(size=10),
                                    fg_color=("#3a3a3a", "#2a2a2a"),
                                    hover_color=("#4a4a4a", "#3a3a3a"),
                                    command=lambda idx=i: self._show_clip(idx))
                btn.pack(side="left", padx=2)

        # Scrollable content area
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=15, pady=(0, 8))

        # Title section
        self._build_field("Title", "title", max_len=100)

        # Description section
        self._build_textarea("Description", "description", max_len=5000)

        # Tags section
        self._build_tags_field()

        # Bottom buttons
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=15, pady=(0, 15))

        self.gen_btn = ctk.CTkButton(btn_frame, text="🔄 Regenerate", height=40,
                                     fg_color=("#3B8ED0", "#1F6AA5"),
                                     hover_color=("#2E7AB8", "#16527D"),
                                     command=self._regenerate)
        self.gen_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))

        self.hashtag_btn = ctk.CTkButton(btn_frame, text="#️⃣ Trending", height=40,
                                         fg_color=("#8E44AD", "#6C3483"),
                                         hover_color=("#9B59B6", "#7D3C98"),
                                         command=self._research_hashtags)
        self.hashtag_btn.pack(side="left", fill="x", expand=True, padx=(5, 5))

        self.copy_btn = ctk.CTkButton(btn_frame, text="📋 Copy All", height=40,
                                      fg_color=("#27ae60", "#1e8449"),
                                      hover_color=("#2ecc71", "#27ae60"),
                                      command=self._copy_all)
        self.copy_btn.pack(side="left", fill="x", expand=True, padx=(5, 5))

        self.save_btn = ctk.CTkButton(btn_frame, text="💾 Save to Clip", height=40,
                                      fg_color=("#3a3a3a", "#2a2a2a"),
                                      hover_color=("#4a4a4a", "#3a3a3a"),
                                      command=self._save_to_clip)
        self.save_btn.pack(side="left", fill="x", expand=True, padx=(5, 0))

        # State
        self._current_index = 0
        self._metadata_cache = {}  # index -> metadata dict

    def _build_field(self, label, key, max_len):
        """Build a single-line input field with character counter"""
        section = ctk.CTkFrame(self.scroll, fg_color=("#2b2b2b", "#1a1a1a"), corner_radius=8)
        section.pack(fill="x", pady=(0, 8))

        top = ctk.CTkFrame(section, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(8, 2))

        ctk.CTkLabel(top, text=label, font=ctk.CTkFont(size=11, weight="bold")).pack(side="left")
        count_label = ctk.CTkLabel(top, text=f"0/{max_len}",
                                   font=ctk.CTkFont(size=9), text_color="gray")
        count_label.pack(side="right")

        entry = ctk.CTkEntry(section, height=34,
                             fg_color=("#1a1a1a", "#0a0a0a"),
                             border_width=1, border_color=("#3a3a3a", "#2a2a2a"))
        entry.pack(fill="x", padx=12, pady=(0, 8))

        def update_count(*_):
            n = len(entry.get())
            color = "red" if n > max_len else "gray"
            count_label.configure(text=f"{n}/{max_len}", text_color=color)

        entry.bind("<KeyRelease>", update_count)

        setattr(self, f"_{key}_entry", entry)
        setattr(self, f"_{key}_count", count_label)

    def _build_textarea(self, label, key, max_len):
        """Build a multi-line textarea with character counter"""
        section = ctk.CTkFrame(self.scroll, fg_color=("#2b2b2b", "#1a1a1a"), corner_radius=8)
        section.pack(fill="x", pady=(0, 8))

        top = ctk.CTkFrame(section, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(8, 2))

        ctk.CTkLabel(top, text=label, font=ctk.CTkFont(size=11, weight="bold")).pack(side="left")
        count_label = ctk.CTkLabel(top, text=f"0/{max_len}",
                                   font=ctk.CTkFont(size=9), text_color="gray")
        count_label.pack(side="right")

        textbox = ctk.CTkTextbox(section, height=120,
                                 fg_color=("#1a1a1a", "#0a0a0a"),
                                 border_width=1, border_color=("#3a3a3a", "#2a2a2a"))
        textbox.pack(fill="x", padx=12, pady=(0, 8))

        def update_count(*_):
            n = len(textbox.get("1.0", "end-1c"))
            color = "red" if n > max_len else "gray"
            count_label.configure(text=f"{n}/{max_len}", text_color=color)

        textbox.bind("<KeyRelease>", update_count)

        setattr(self, f"_{key}_entry", textbox)
        setattr(self, f"_{key}_count", count_label)

    def _build_tags_field(self):
        """Build the tags field"""
        section = ctk.CTkFrame(self.scroll, fg_color=("#2b2b2b", "#1a1a1a"), corner_radius=8)
        section.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(section, text="Tags", font=ctk.CTkFont(size=11, weight="bold"),
                     anchor="w").pack(fill="x", padx=12, pady=(8, 2))

        self._tags_entry = ctk.CTkTextbox(section, height=80,
                                          fg_color=("#1a1a1a", "#0a0a0a"),
                                          border_width=1, border_color=("#3a3a3a", "#2a2a2a"))
        self._tags_entry.pack(fill="x", padx=12, pady=(0, 4))

        ctk.CTkLabel(section, text="Comma-separated tags for YouTube/TikTok",
                     font=ctk.CTkFont(size=9), text_color="gray").pack(anchor="w", padx=12, pady=(0, 8))

    def _show_clip(self, index):
        """Show metadata for a specific clip (switch tabs)"""
        # Save current state to cache
        self._save_current_to_cache()

        self._current_index = index
        clip = self.clips[index]

        # Load from cache or generate
        meta = self._metadata_cache.get(index)
        if meta:
            self._set_metadata(meta)
        else:
            self._generate_for_index(index)

    def _save_current_to_cache(self):
        """Save current UI values to the metadata cache"""
        idx = self._current_index
        self._metadata_cache[idx] = self._collect_metadata()

    def _collect_metadata(self) -> dict:
        """Collect metadata from UI fields"""
        title = self._title_entry.get().strip()
        desc = self._description_entry.get("1.0", "end-1c").strip()
        tags_raw = self._tags_entry.get("1.0", "end-1c").strip()
        tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
        return {"title": title, "description": desc, "tags": tags}

    def _set_metadata(self, meta: dict):
        """Display metadata in UI fields"""
        self._title_entry.delete(0, "end")
        self._title_entry.insert(0, meta.get("title", ""))
        self._description_entry.delete("1.0", "end")
        self._description_entry.insert("1.0", meta.get("description", ""))
        self._tags_entry.delete("1.0", "end")
        tags = meta.get("tags", [])
        self._tags_entry.insert("1.0", ", ".join(tags))

    def _generate_for_index(self, index):
        """Generate SEO metadata for a clip"""
        if index >= len(self.clips):
            return

        clip = self.clips[index]
        self.gen_btn.configure(state="disabled", text="Generating...")
        self._title_entry.delete(0, "end")
        self._title_entry.insert(0, "Generating...")
        self._description_entry.delete("1.0", "end")
        self._tags_entry.delete("1.0", "end")

        def do_generate():
            try:
                from backend.seo_utils import generate_seo_metadata
                metadata = generate_seo_metadata(
                    self.yt_client,
                    clip.get("title", "Untitled"),
                    clip.get("hook_text", clip.get("title", "")),
                    self.model,
                    self.temperature
                )
                self.after(0, lambda: self._on_generated(index, metadata))
            except Exception as e:
                # Fallback metadata
                fallback = {
                    "title": f"🔥 {clip.get('title', 'Untitled')}"[:100],
                    "description": f"{clip.get('hook_text', '')}\n\n#shorts #viral #fyp",
                    "tags": ["shorts", "viral", "fyp"]
                }
                self.after(0, lambda: self._on_generated(index, fallback))

        threading.Thread(target=do_generate, daemon=True).start()

    def _on_generated(self, index, metadata):
        """Handle generated metadata"""
        self._metadata_cache[index] = metadata
        self._current_index = index
        self._set_metadata(metadata)
        self.gen_btn.configure(state="normal", text="🔄 Regenerate")

    def _regenerate(self):
        """Regenerate metadata for the current clip"""
        # Clear cache for current index
        self._metadata_cache.pop(self._current_index, None)
        self._generate_for_index(self._current_index)

    def _research_hashtags(self):
        """Research trending, niche-aware hashtags (High-Impact Feature #4)."""
        clip = self.clips[self._current_index]
        self.hashtag_btn.configure(state="disabled", text="Researching...")

        def do_research():
            try:
                from hashtag_researcher import HashtagResearcher
                researcher = HashtagResearcher(
                    client=self.yt_client,
                    model=self.model,
                    temperature=self.temperature,
                )
                tags = researcher.research(
                    clip.get("title", "Untitled"),
                    hook_text=clip.get("hook_text", clip.get("title", "")),
                    transcript_text=clip.get("transcript_text", ""),
                    platform="youtube",
                    max_tags=15,
                    use_ai=True,
                )
                self.after(0, lambda: self._on_hashtags_done(tags))
            except Exception as e:
                self.after(0, lambda: self._on_hashtags_done(None, str(e)))

        threading.Thread(target=do_research, daemon=True).start()

    def _on_hashtags_done(self, tags, error=None):
        """Handle researched hashtags."""
        self.hashtag_btn.configure(state="normal", text="#️⃣ Trending")
        if error or not tags:
            messagebox.showwarning(
                "Hashtag Research",
                f"Could not research trending hashtags:\n{error or 'No tags returned'}\n\n"
                "Showing existing tags.",
                parent=self,
            )
            return
        # Merge with any existing tags in the field
        current_raw = self._tags_entry.get("1.0", "end-1c").strip()
        current = [t.strip() for t in current_raw.split(",") if t.strip()]
        seen = set()
        merged = []
        for t in current + tags:
            key = t.lower().lstrip("#")
            if key not in seen:
                seen.add(key)
                merged.append(t)
        self._tags_entry.delete("1.0", "end")
        self._tags_entry.insert("1.0", ", ".join(merged))
        messagebox.showinfo(
            "Hashtags Updated",
            f"Merged {len(tags)} researched hashtags.\nTotal: {len(merged)} tags.",
            parent=self,
        )

    def _copy_all(self):
        """Copy all metadata to clipboard"""
        meta = self._collect_metadata()
        tags_str = ", ".join(meta.get("tags", []))
        text = f"TITLE:\n{meta.get('title', '')}\n\nDESCRIPTION:\n{meta.get('description', '')}\n\nTAGS:\n{tags_str}"

        self.clipboard_clear()
        self.clipboard_append(text)
        messagebox.showinfo("Copied", "SEO metadata copied to clipboard!", parent=self)

    def _save_to_clip(self):
        """Save metadata to the clip's data.json"""
        meta = self._collect_metadata()
        clip = self.clips[self._current_index]
        folder = clip.get("folder")

        if not folder or not Path(folder).exists():
            messagebox.showerror("Error", "Clip folder not found", parent=self)
            return

        data_file = Path(folder) / "data.json"
        try:
            if data_file.exists():
                with open(data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
            else:
                data = {}

            data["youtube_title"] = meta.get("title", "")
            data["youtube_description"] = meta.get("description", "")
            data["youtube_tags"] = meta.get("tags", [])

            with open(data_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            messagebox.showinfo("Saved", f"SEO metadata saved to:\n{data_file.name}", parent=self)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save: {e}", parent=self)
