Act as an expert Python developer specializing in desktop applications and low-level audio processing. I am building a desktop app and need to implement a continuous 'voice hook' (real-time audio recording/listening and voice activity detection).

Currently, my audio capture feels 'raw'—it has too much background noise, noticeable latency, and lacks the polished feel of professional applications.

Please provide a robust Python architecture and code examples that address the following:

Library Selection: Recommend the most reliable Python packages for real-time audio stream capture (e.g., sounddevice vs pyaudio) and Voice Activity Detection (e.g., webrtcvad).

Optimal Audio Configuration: Code to initialize the audio stream with professional parameters (e.g., 16kHz or 48kHz sample rate, 16-bit depth, mono channel) optimized for voice recognition.

Audio Pre-processing: Strategies and code snippets to apply Noise Suppression and Automatic Gain Control (AGC) in Python in real-time, perhaps using WebRTC DSP wrappers or lightweight filtering.

Concurrency & Thread Management: A code snippet demonstrating how to handle the audio callback and process the incoming audio chunks using threading or multiprocessing so the intensive audio processing does not block the main application loop or cause buffer overflows.

Buffer Management: Best practices for setting chunk or blocksize to achieve a low-latency response without stuttering or audio dropouts