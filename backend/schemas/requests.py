"""
Pydantic request/response models for YT Short Clipper API.
Mirrors the frontend React payloads exactly.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


# ── Process Manual / AI ──

class ManualClipItem(BaseModel):
    start_time: str = Field(..., description="HH:MM:SS,mmm")
    end_time: str = Field(..., description="HH:MM:SS,mmm")
    duration_seconds: float = 0
    title: str = ""
    hook_text: str = ""
    description: str = ""
    virality_score: int = 0


class ProcessManualRequest(BaseModel):
    url: str
    clips: list[ManualClipItem]
    add_captions: bool = False
    add_hook: bool = False
    subtitle_language: str = "id"


class ProcessAIRequest(BaseModel):
    url: str
    num_clips: int = 10
    add_captions: bool = True
    add_hook: bool = True
    subtitle_language: str = "id"


# ── Settings ──

class SettingsRequest(BaseModel):
    settings: dict


class ValidateAPIRequest(BaseModel):
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4.1"


# ── Social Upload ──

class YouTubeUploadRequest(BaseModel):
    video_path: str
    title: str = "Untitled"
    description: str = ""
    tags: list[str] = []
    privacy_status: str = "private"


class YouTubeBatchItem(BaseModel):
    video_path: str
    title: str = "Untitled"
    description: str = ""
    tags: list[str] = []
    privacy_status: str = "private"


class YouTubeBatchRequest(BaseModel):
    videos: list[YouTubeBatchItem]


class FacebookUploadRequest(BaseModel):
    video_path: str
    title: str = "Untitled"
    description: str = ""


class ReplizUploadRequest(BaseModel):
    video_path: str
    title: str = "Untitled"
    description: str = ""
    platforms: list[str] = ["youtube", "tiktok", "instagram"]
    access_key: str = ""
    secret_key: str = ""


class TikTokUploadRequest(BaseModel):
    video_path: str
    caption: str = ""
    privacy_level: str = "SELF_ONLY"
    allow_comments: bool = True
    allow_duet: bool = True
    allow_stitch: bool = True


# ── Highlights ──

class HighlightFindRequest(BaseModel):
    url: str
    num_clips: int = 10
    subtitle_language: str = "id"
    whisper_fallback: bool = False
    whisper_model: str = "whisper-1"


class SelectedHighlightItem(BaseModel):
    start_time: str
    end_time: str
    title: str = ""
    hook_text: str = ""
    description: str = ""
    virality_score: float = 5.0
    transcript_text: str = ""
    custom_audio_path: str = ""
    id: str = ""
    pan_segments: list[dict] = Field(default_factory=list)
    speaker_segments: list[dict] = Field(default_factory=list)


class HighlightProcessRequest(BaseModel):
    url: str
    selected_highlights: list[SelectedHighlightItem]
    add_captions: bool = True
    add_hook: bool = True
    session_dir: str = ""
    session_id: str = ""


class HighlightDownloadedRequest(BaseModel):
    session_dir: str
    highlight_id: str


# ── Batch ──

class BatchProcessItem(BaseModel):
    url: str
    num_clips: int = 5
    add_captions: bool = True
    add_hook: bool = True


class BatchProcessRequest(BaseModel):
    urls: list[BatchProcessItem]


# ── Advanced Tools ──

class BRollInjectRequest(BaseModel):
    main_video_path: str
    broll_video_path: str = ""
    keywords: dict[str, str] = {}
    max_inserts: int = 5
    show_duration: float = 1.6


class MusicMixRequest(BaseModel):
    video_path: str
    music_path: str = ""
    main_volume: float = 1.0
    bg_volume: float = 0.15
    ducking: bool = True


class ComposeRequest(BaseModel):
    video_paths: list[str]
    transition: str = "fade"
    transition_duration: float = 0.5
    title_text: str = ""


class HashtagResearchRequest(BaseModel):
    clip_title: str
    hook_text: str = ""
    transcript_text: str = ""
    platform: str = "youtube"
    max_tags: int = 12


# ── SEO ──

class SEODataItem(BaseModel):
    title: str = ""
    hook_text: str = ""
    transcript_text: str = ""


class SEORequest(BaseModel):
    clip_data: SEODataItem
    session_id: str = ""
    clip_id: str = ""
    model: str = "gpt-4.1"
    temperature: float = 1.0
    platform: str = "youtube"
    research_tags: bool = True
    max_tags: int = 12


class SEOBatchRequest(BaseModel):
    clips: list[SEODataItem]
    model: str = "gpt-4.1"
    temperature: float = 1.0
    platform: str = "youtube"
    research_tags: bool = True
    max_tags: int = 12


class SEOSaveRequest(BaseModel):
    youtube_title: str = ""
    youtube_description: str = ""
    youtube_tags: list[str] = Field(default_factory=list)


# ── Clip Download ──

class ClipDownloadRequest(BaseModel):
    url: str
    start_time: str
    end_time: str
    session_dir: str = ""
    title: str = ""
    clip_id: str = ""


class RenderJob(BaseModel):
    source_path: str
    output_filename: str
    start: float
    end: float
    crop: str = ""


class SessionDeleteRequest(BaseModel):
    session_dir: str


class ClipStatusUpdateRequest(BaseModel):
    is_downloaded: str = ""
    pan_segments: list[dict] | None = None


# ── Hook ──

class HookAddRequest(BaseModel):
    video_path: str
    hook_text: str
    voice_model: str = ""
    output_path: str = ""


# ── Credit ──

class CreditSettings(BaseModel):
    text: str = "Thanks for watching!"
    position_x: float = 0.5
    position_y: float = 0.9
    size: int = 30
    opacity: float = 0.85
    color: str = "#ffffff"
    box: bool = True


class CreditEditRequest(BaseModel):
    video_path: str
    credit_settings: CreditSettings = Field(default_factory=CreditSettings)


# ── Contact ──

class ContactFormRequest(BaseModel):
    name: str
    email: str
    phone: str = ""
    subject: str = "General"
    message: str


# ── Caption / Render ──

class CaptionSettings(BaseModel):
    font: str = "Impact"
    override: str = ""
    enabled: bool = True
    text_color: str = "#ffffff"
    bg_color: str = "#000000"
    font_size: int = 65
    bg_opacity: float = 0.45
    position_x: float = 0.5
    position_y: float = 0.85
    stroke_color: str = "#000000"


class HookSettings(BaseModel):
    font: str = "Impact"
    font_path: str = ""
    font_size: int = 90
    font_color: str = "#ffffff"
    bg_enabled: bool = True
    bg_color: str = "#000000"
    bg_opacity: float = 0.6
    stroke_enabled: bool = False
    stroke_color: str = "#000000"
    position_x: float = 0.5
    position_y: float = 0.15


class RenderClipRequest(BaseModel):
    clip_id: str
    trim_start: float
    trim_end: float
    aspect_ratio: str = "9:16"
    hook_text: str = ""
    hook_position_x: float = 50.0
    hook_position_y: float = 15.0
    captions_enabled: bool = True
    caption_font: str = "mrbeast"
    font_override: str = ""
    caption_settings: CaptionSettings = Field(default_factory=CaptionSettings)
    hook_settings: HookSettings | None = None
    # Trending audio overlay — mixed low under speech for FYP push.
    # Absolute path on disk (from /api/sessions/{id}/trending-audio upload).
    trending_audio_path: str = ""
    trending_audio_volume: float = 0.10
    trending_audio_ducking: bool = True
