import os
import io
import re
import wave
import base64
import asyncio
from typing import Generator, AsyncGenerator, Optional, List
from tools.app_paths import bundled, data_dir

class PiperTTSEngine:
    """
    Ultra-low latency Neural TTS Engine powered by Piper ONNX.
    Delivers sub-50ms time-to-first-audio (TTFA) for conversational real-time AI.
    """

    _instance: Optional['PiperTTSEngine'] = None

    def __init__(self, model_name: str = "en_US-lessac-medium.onnx"):
        # Voices placed in the user data folder win over ones shipped with the app.
        user_voices = os.path.join(data_dir(), "assets", "piper_voices")
        self.model_dir = user_voices if os.path.exists(os.path.join(user_voices, model_name)) \
            else bundled("assets", "piper_voices")
        self.model_path = os.path.join(self.model_dir, model_name)
        self.config_path = os.path.join(self.model_dir, f"{model_name}.json")
        self.voice = None
        self._load_voice()

    @classmethod
    def get_instance(cls) -> 'PiperTTSEngine':
        if cls._instance is None:
            cls._instance = PiperTTSEngine()
        return cls._instance

    def _load_voice(self):
        if not os.path.exists(self.model_path) or not os.path.exists(self.config_path):
            print(f"[PiperTTS] Voice model not found at {self.model_path}. Will fallback to standard TTS.")
            return

        try:
            from piper.voice import PiperVoice
            print(f"[PiperTTS] Loading Piper ONNX Voice from {self.model_path}...")
            self.voice = PiperVoice.load(self.model_path, config_path=self.config_path)
            print(f"[PiperTTS] Loaded voice successfully! (Sample rate: {self.sample_rate}Hz)")
        except Exception as e:
            print(f"[PiperTTS] Error loading Piper Voice: {e}")
            self.voice = None

    @property
    def is_available(self) -> bool:
        return self.voice is not None

    @property
    def sample_rate(self) -> int:
        if self.voice and hasattr(self.voice, 'config') and hasattr(self.voice.config, 'sample_rate'):
            return self.voice.config.sample_rate
        return 22050

    def synthesize_pcm_chunks(self, text: str) -> Generator[bytes, None, None]:
        """
        Synthesize text into a sequence of raw 16-bit PCM audio chunks.
        """
        if not self.is_available or not text or not text.strip():
            return

        clean_text = self._clean_text_for_speech(text)
        if not clean_text:
            return

        try:
            for chunk in self.voice.synthesize(clean_text):
                if hasattr(chunk, 'audio_int16_bytes') and chunk.audio_int16_bytes:
                    yield chunk.audio_int16_bytes
        except Exception as e:
            print(f"[PiperTTS] Synthesis error: {e}")

    def synthesize_wav(self, text: str) -> Optional[bytes]:
        """
        Synthesize full sentence into a valid in-memory WAV byte stream.
        """
        pcm_frames = list(self.synthesize_pcm_chunks(text))
        if not pcm_frames:
            return None

        pcm_data = b"".join(pcm_frames)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self.sample_rate)
            wf.writeframes(pcm_data)
        return buf.getvalue()

    @staticmethod
    def _clean_text_for_speech(text: str) -> str:
        """Strip markdown syntax, code snippets, URLs and unsupported symbols."""
        text = re.sub(r'```[\s\S]*?```', '', text)  # Strip code blocks
        text = re.sub(r'`[^`]*`', '', text)          # Strip inline code
        text = re.sub(r'https?://\S+', 'link', text) # Replace links
        text = re.sub(r'[*_#>\-\[\]\(\)]', ' ', text)# Remove markdown formatting
        text = re.sub(r'\s+', ' ', text).strip()
        return text

class SentenceStreamBuffer:
    """
    Buffers streaming LLM tokens and yields complete clauses/sentences
    as soon as punctuation delimiters are reached for real-time audio pipeline.
    """

    # Delimiters to trigger speech chunks
    PUNCTUATION_SPLIT = re.compile(r'([.!?;:\n]+|,\s+)')

    def __init__(self, min_clause_chars: int = 15):
        self.buffer = ""
        self.min_clause_chars = min_clause_chars

    def add_token(self, token: str) -> List[str]:
        """Add a token and return any completed sentences/clauses ready for TTS."""
        self.buffer += token
        ready_chunks = []

        # Find matches for sentence endings or natural breath pauses
        parts = self.PUNCTUATION_SPLIT.split(self.buffer)
        
        # When split regex has capturing group: [text, punct, text, punct, ...]
        if len(parts) >= 3:
            # We have at least one complete (clause + punct)
            combined = ""
            i = 0
            while i < len(parts) - 1:
                clause = parts[i] + parts[i + 1]
                combined += clause
                i += 2

            if len(combined.strip()) >= self.min_clause_chars:
                ready_chunks.append(combined.strip())
                # Remaining unfinalized text
                self.buffer = "".join(parts[i:])
            else:
                # Keep accumulating until min_clause_chars is met
                pass

        return ready_chunks

    def flush(self) -> Optional[str]:
        """Flush any remaining text in the buffer (e.g. at the end of LLM generation)."""
        remaining = self.buffer.strip()
        self.buffer = ""
        return remaining if remaining else None
