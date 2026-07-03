"""
Real-time "voice hook" listener: continuous microphone capture + Voice
Activity Detection (VAD), with light noise suppression / AGC pre-processing,
built for low latency and a polished (non-choppy, non-noisy) feel.

Architecture
------------
    mic --(sounddevice callback, audio thread)--> bounded queue.Queue
                                                        |
                                          (worker thread, daemon)
                                                        v
                                   preprocess (DC-block, AGC, noise gate)
                                                        v
                                          WebRTC VAD (10/20/30ms frames)
                                                        v
                                 ring buffer (pre-roll) + hangover padding
                                                        v
                              on_speech_start / on_speech_chunk / on_speech_end

Design notes
------------
- Library choice: ``sounddevice`` (PortAudio bindings) over ``pyaudio``.
  sounddevice ships PortAudio wheels for Windows/macOS/Linux (no separate
  ``portaudio19-dev`` install step like PyAudio often needs), returns
  numpy arrays directly, and its callback API is simpler to reason about.
- VAD choice: ``webrtcvad`` — the same battle-tested VAD used inside
  Chrome/WebRTC. It requires 16-bit mono PCM at 8/16/32/48 kHz, in frames
  of exactly 10, 20, or 30 ms. We standardize on 16 kHz which is the sweet
  spot for speech: enough bandwidth for intelligibility/ASR, low enough to
  keep CPU/bandwidth minimal (Whisper etc. also expect 16 kHz mono).
- The audio callback (called on PortAudio's own real-time thread) does the
  absolute minimum: copy bytes into a bounded queue. All DSP/VAD work
  happens on a separate consumer thread so we never block or stall the
  audio driver — blocking that thread causes crackles/dropouts.
- The queue is bounded (``maxsize``) and uses a drop-oldest policy under
  overload, so a slow consumer degrades gracefully (skips old audio)
  instead of growing memory unbounded or backing up the audio thread.
"""

from __future__ import annotations

import collections
import queue
import threading
import time
from dataclasses import dataclass
from typing import Callable, Deque, Optional

import numpy as np

try:
    import sounddevice as sd
except Exception:  # pragma: no cover - optional dependency at import time
    sd = None

try:
    import webrtcvad
except Exception:  # pragma: no cover - optional dependency at import time
    webrtcvad = None


# ----------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------
@dataclass
class AudioConfig:
    """Professional defaults tuned for voice / speech recognition."""

    sample_rate: int = 16000       # Hz — webrtcvad supports 8000/16000/32000/48000
    channels: int = 1              # mono — VAD and ASR both expect mono
    frame_ms: int = 20             # webrtcvad requires 10 / 20 / 30 ms frames
    vad_aggressiveness: int = 2    # 0 (least aggressive) .. 3 (most aggressive)
    pre_roll_ms: int = 300         # audio kept *before* speech is confirmed
    hangover_ms: int = 400         # trailing silence allowed before speech "ends"
    queue_max_frames: int = 200    # backpressure limit (~4s of audio at 20ms/frame)

    @property
    def frame_samples(self) -> int:
        return int(self.sample_rate * self.frame_ms / 1000)

    @property
    def frame_bytes(self) -> int:
        return self.frame_samples * 2  # int16 = 2 bytes/sample

    @property
    def pre_roll_frames(self) -> int:
        return max(1, self.pre_roll_ms // self.frame_ms)

    @property
    def hangover_frames(self) -> int:
        return max(1, self.hangover_ms // self.frame_ms)


# ----------------------------------------------------------------------
# Lightweight real-time pre-processing: DC-block + noise gate + AGC
# ----------------------------------------------------------------------
class AudioPreprocessor:
    """Cheap, allocation-light per-frame cleanup.

    This is NOT a substitute for a full noise-suppression model (RNNoise /
    DeepFilterNet). It's the "polish" pass that removes the most common
    causes of a "raw" sound: DC offset, low-level hiss below a floor, and
    inconsistent mic levels — all in well under 1 ms per 20 ms frame.

    For heavier noise suppression, swap in WebRTC's own APM via the
    ``webrtc-audio-processing`` bindings, or an RNNoise wrapper — both
    operate on the same 16-bit PCM frames and can be dropped into
    ``process()`` without touching the rest of this module.
    """

    def __init__(self, noise_floor_rms: float = 150.0, target_rms: float = 3000.0,
                 agc_attack: float = 0.5, agc_release: float = 0.05):
        self._dc_avg = 0.0
        self._gain = 1.0
        self.noise_floor_rms = noise_floor_rms
        self.target_rms = target_rms
        self.agc_attack = agc_attack     # how fast gain climbs up (quiet -> loud correction)
        self.agc_release = agc_release   # how fast gain relaxes back down (avoids pumping)

    def process(self, frame: np.ndarray) -> np.ndarray:
        """``frame`` is int16 mono samples. Returns cleaned int16 samples."""
        x = frame.astype(np.float32)

        # 1) DC-block: remove slow-moving offset (cheap 1-pole high-pass)
        self._dc_avg = 0.995 * self._dc_avg + 0.005 * float(np.mean(x))
        x -= self._dc_avg

        rms = float(np.sqrt(np.mean(x * x)) + 1e-6)

        # 2) Noise gate: attenuate frames that are almost certainly just
        #    room hiss / fan noise rather than voice.
        if rms < self.noise_floor_rms:
            x *= 0.15

        # 3) Automatic Gain Control: smoothly nudge level toward target_rms.
        #    Asymmetric attack/release avoids audible "pumping".
        desired_gain = self.target_rms / rms if rms > 1.0 else self._gain
        desired_gain = float(np.clip(desired_gain, 0.5, 8.0))
        rate = self.agc_attack if desired_gain > self._gain else self.agc_release
        self._gain += (desired_gain - self._gain) * rate
        x *= self._gain

        np.clip(x, -32768, 32767, out=x)
        return x.astype(np.int16)


# ----------------------------------------------------------------------
# Voice Activity Detector wrapper (webrtcvad) with pre-roll + hangover
# ----------------------------------------------------------------------
class SpeechSegmenter:
    """Turns a stream of fixed-size PCM frames into speech segment events.

    Keeps a rolling pre-roll buffer so the *start* of an utterance (which
    triggers VAD only after a few voiced frames) isn't clipped, and applies
    a hangover so brief pauses inside a sentence don't fragment it into
    multiple segments.
    """

    def __init__(self, config: AudioConfig,
                 on_speech_start: Optional[Callable[[], None]] = None,
                 on_speech_chunk: Optional[Callable[[bytes], None]] = None,
                 on_speech_end: Optional[Callable[[bytes], None]] = None):
        if webrtcvad is None:
            raise RuntimeError("webrtcvad is not installed. pip install webrtcvad")
        self.cfg = config
        self.vad = webrtcvad.Vad(config.vad_aggressiveness)
        self.on_speech_start = on_speech_start
        self.on_speech_chunk = on_speech_chunk
        self.on_speech_end = on_speech_end

        self._pre_roll: Deque[bytes] = collections.deque(maxlen=config.pre_roll_frames)
        self._in_speech = False
        self._silence_run = 0
        self._segment_bytes = bytearray()

    def feed(self, frame_bytes: bytes) -> None:
        """Feed one exact-size PCM frame (call this from the consumer thread)."""
        is_speech = self.vad.is_speech(frame_bytes, self.cfg.sample_rate)

        if not self._in_speech:
            self._pre_roll.append(frame_bytes)
            if is_speech:
                self._in_speech = True
                self._silence_run = 0
                self._segment_bytes = bytearray(b"".join(self._pre_roll))
                if self.on_speech_start:
                    self.on_speech_start()
                if self.on_speech_chunk:
                    self.on_speech_chunk(bytes(self._segment_bytes))
            return

        # Currently inside a speech segment
        self._segment_bytes += frame_bytes
        if self.on_speech_chunk:
            self.on_speech_chunk(frame_bytes)

        if is_speech:
            self._silence_run = 0
        else:
            self._silence_run += 1
            if self._silence_run >= self.cfg.hangover_frames:
                # Utterance ended
                finished = bytes(self._segment_bytes)
                self._in_speech = False
                self._silence_run = 0
                self._segment_bytes = bytearray()
                self._pre_roll.clear()
                if self.on_speech_end:
                    self.on_speech_end(finished)


# ----------------------------------------------------------------------
# Continuous listener: audio thread (producer) + worker thread (consumer)
# ----------------------------------------------------------------------
class VoiceHookListener:
    """Continuously listens to the microphone and emits speech segments.

    Usage::

        def on_end(pcm_bytes: bytes):
            print(f"utterance captured: {len(pcm_bytes)/2/16000:.2f}s")

        hook = VoiceHookListener(on_speech_end=on_end)
        hook.start()
        ...
        hook.stop()
    """

    def __init__(self, config: Optional[AudioConfig] = None,
                 on_speech_start: Optional[Callable[[], None]] = None,
                 on_speech_chunk: Optional[Callable[[bytes], None]] = None,
                 on_speech_end: Optional[Callable[[bytes], None]] = None,
                 device: Optional[int] = None):
        if sd is None:
            raise RuntimeError("sounddevice is not installed. pip install sounddevice")

        self.cfg = config or AudioConfig()
        self.device = device
        self.preprocessor = AudioPreprocessor()
        self.segmenter = SpeechSegmenter(
            self.cfg,
            on_speech_start=on_speech_start,
            on_speech_chunk=on_speech_chunk,
            on_speech_end=on_speech_end,
        )

        # Bounded queue: if the consumer falls behind, drop the oldest
        # frame rather than blocking the real-time audio callback.
        self._queue: "queue.Queue[bytes]" = queue.Queue(maxsize=self.cfg.queue_max_frames)
        self._stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._stream: Optional[object] = None
        self._dropped_frames = 0

    # -- PortAudio callback: runs on PortAudio's real-time thread ---------
    def _audio_callback(self, indata, frames, time_info, status):
        if status:
            # Overflow/underflow flags land here; log but never raise/block.
            pass
        pcm = (indata[:, 0] * 32767.0).astype(np.int16).tobytes() \
            if indata.dtype != np.int16 else indata[:, 0].tobytes()
        try:
            self._queue.put_nowait(pcm)
        except queue.Full:
            # Drop-oldest backpressure policy: keep audio flowing rather
            # than ever blocking the driver's callback thread.
            try:
                self._queue.get_nowait()
                self._queue.put_nowait(pcm)
            except queue.Empty:
                pass
            self._dropped_frames += 1

    # -- Consumer thread: DSP + VAD off the real-time path ----------------
    def _worker_loop(self):
        cfg = self.cfg
        leftover = bytearray()
        while not self._stop_event.is_set():
            try:
                pcm = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue

            leftover += pcm
            # Re-chunk into exact VAD frame sizes (PortAudio blocksize and
            # VAD frame size are configured to match, but this guards
            # against any driver-side rounding).
            while len(leftover) >= cfg.frame_bytes:
                frame_bytes = bytes(leftover[:cfg.frame_bytes])
                del leftover[:cfg.frame_bytes]

                frame = np.frombuffer(frame_bytes, dtype=np.int16)
                cleaned = self.preprocessor.process(frame)
                self.segmenter.feed(cleaned.tobytes())

    # -- Public control ----------------------------------------------------
    def start(self) -> None:
        if self._stream is not None:
            return
        self._stop_event.clear()
        self._worker = threading.Thread(target=self._worker_loop, daemon=True, name="voice-hook-worker")
        self._worker.start()

        self._stream = sd.InputStream(
            samplerate=self.cfg.sample_rate,
            channels=self.cfg.channels,
            dtype="int16",
            blocksize=self.cfg.frame_samples,   # exact VAD frame size: no re-buffering jitter
            latency="low",                      # ask PortAudio for the smallest safe buffer
            device=self.device,
            callback=self._audio_callback,
        )
        self._stream.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        if self._worker is not None:
            self._worker.join(timeout=2.0)
            self._worker = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.stop()

    @property
    def dropped_frames(self) -> int:
        """Number of frames dropped due to a slow consumer (backpressure)."""
        return self._dropped_frames


if __name__ == "__main__":
    # Minimal manual smoke test: talk into the mic, Ctrl+C to stop.
    def _start():
        print("[voice_hook] speech started")

    def _end(pcm: bytes):
        secs = len(pcm) / 2 / AudioConfig().sample_rate
        print(f"[voice_hook] speech ended ({secs:.2f}s, {len(pcm)} bytes)")

    listener = VoiceHookListener(on_speech_start=_start, on_speech_end=_end)
    listener.start()
    print("Listening... Ctrl+C to stop.")
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        listener.stop()
        print(f"Dropped frames: {listener.dropped_frames}")
