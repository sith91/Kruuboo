import os
import io
import wave
import numpy as np
import onnxruntime as ort
from typing import Optional, Callable, Generator, Tuple

class SileroVADStream:
    """
    Ultra-low latency streaming Voice Activity Detection (VAD) powered by Silero VAD (ONNX).
    Processes raw 16kHz audio in real-time chunks (512 samples / 32ms) to detect speech onset,
    ongoing speech, and natural silence completion for barge-in and conversational turn-taking.
    """

    def __init__(
        self,
        model_path: Optional[str] = None,
        sample_rate: int = 16000,
        threshold: float = 0.5,
        min_speech_ms: int = 100,
        silence_timeout_ms: int = 400,
    ):
        self.sample_rate = sample_rate
        self.threshold = threshold
        self.min_speech_ms = min_speech_ms
        self.silence_timeout_ms = silence_timeout_ms

        if model_path is None:
            default_path = os.path.join(
                os.path.dirname(__file__), "..", "assets", "silero_vad.onnx"
            )
            model_path = default_path if os.path.exists(default_path) else "assets/silero_vad.onnx"

        self.model_path = model_path
        self.session: Optional[ort.InferenceSession] = None
        self._init_session()
        self.reset()

    def _init_session(self):
        if os.path.exists(self.model_path):
            try:
                opts = ort.SessionOptions()
                opts.inter_op_num_threads = 1
                opts.intra_op_num_threads = 1
                opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                self.session = ort.InferenceSession(self.model_path, sess_options=opts, providers=["CPUExecutionProvider"])
            except Exception as e:
                print(f"[VAD] Failed to initialize ONNX session: {e}")
                self.session = None
        else:
            print(f"[VAD] Warning: Model file not found at {self.model_path}")
            self.session = None

    def reset(self):
        """Reset internal recurrent state and speech tracking buffers."""
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, 64), dtype=np.float32)
        self._is_speaking = False
        self._speech_frames = []
        self._pre_speech_ring_buffer = []  # Ring buffer of ~150ms before speech
        self._max_pre_speech_chunks = 5
        self._silence_chunks = 0
        self._speech_chunks = 0
        self._chunks_for_silence = int(self.silence_timeout_ms / 32)
        self._chunks_for_min_speech = int(self.min_speech_ms / 32)

    def process_chunk(self, chunk_bytes: bytes) -> Tuple[str, Optional[bytes], float]:
        """
        Process a 32ms (512 samples @ 16kHz) PCM int16 or float32 audio chunk.
        
        Returns:
            Tuple[event, speech_bytes_if_ended, speech_probability]
            Events:
                - "silent": Silence / background noise
                - "speech_start": User started speaking (Trigger Barge-In / Interruption)
                - "speaking": Ongoing speech detected
                - "speech_end": User finished speaking, returns full concatenated PCM bytes
        """
        # Convert raw bytes to float32 numpy array normalized to [-1.0, 1.0]
        if len(chunk_bytes) == 0:
            return "silent", None, 0.0

        if len(chunk_bytes) % 2 != 0:
            # Drop trailing odd byte if chunk was fragmented
            chunk_bytes = chunk_bytes[:-1]

        audio_int16 = np.frombuffer(chunk_bytes, dtype=np.int16)
        if len(audio_int16) == 0:
            return "silent", None, 0.0

        audio_float = audio_int16.astype(np.float32) / 32768.0

        # Silero VAD expects chunks of exactly 512 samples at 16kHz
        prob = self._run_inference(audio_float)

        event = "silent"
        final_audio = None

        if prob >= self.threshold:
            self._silence_chunks = 0
            self._speech_chunks += 1

            if not self._is_speaking:
                if self._speech_chunks >= 2:  # Confirm ~64ms of speech to prevent clicks
                    self._is_speaking = True
                    event = "speech_start"
                    # Include pre-speech buffer for clean word starts
                    self._speech_frames = list(self._pre_speech_ring_buffer)
            else:
                event = "speaking"

            if self._is_speaking:
                self._speech_frames.append(chunk_bytes)

        else:
            # Below threshold -> silence or pause
            if self._is_speaking:
                self._silence_chunks += 1
                self._speech_frames.append(chunk_bytes)

                if self._silence_chunks >= self._chunks_for_silence:
                    # User finished speaking!
                    self._is_speaking = False
                    event = "speech_end"
                    final_audio = b"".join(self._speech_frames)
                    self._speech_frames = []
                    self._silence_chunks = 0
                    self._speech_chunks = 0
                else:
                    event = "speaking"
            else:
                # Track pre-speech audio
                self._speech_chunks = 0
                self._pre_speech_ring_buffer.append(chunk_bytes)
                if len(self._pre_speech_ring_buffer) > self._max_pre_speech_chunks:
                    self._pre_speech_ring_buffer.pop(0)

        return event, final_audio, prob

    def _run_inference(self, audio_chunk: np.ndarray) -> float:
        """Runs the ONNX model on a chunk of 512 samples."""
        if self.session is None:
            # Fallback energy-based VAD if model is missing
            rms = np.sqrt(np.mean(audio_chunk ** 2)) if len(audio_chunk) > 0 else 0
            return 1.0 if rms > 0.03 else 0.0

        try:
            # Pad or slice to 512 samples
            if len(audio_chunk) < 512:
                audio_chunk = np.pad(audio_chunk, (0, 512 - len(audio_chunk)))
            elif len(audio_chunk) > 512:
                audio_chunk = audio_chunk[:512]

            input_data = np.expand_dims(audio_chunk, axis=0)  # (1, 512)
            sr = np.array(self.sample_rate, dtype=np.int64)

            # Silero VAD v4/v5 ONNX interface
            inputs = {
                self.session.get_inputs()[0].name: input_data,
                self.session.get_inputs()[1].name: self._state,
                self.session.get_inputs()[2].name: sr,
            }

            outputs = self.session.run(None, inputs)
            prob = float(outputs[0][0][0]) if len(outputs[0].shape) > 1 else float(outputs[0][0])
            self._state = outputs[1]
            return prob

        except Exception as e:
            # Try v5 signature if v4 inputs differed
            try:
                inputs = {
                    "input": input_data,
                    "state": self._state,
                    "sr": sr
                }
                outputs = self.session.run(None, inputs)
                self._state = outputs[1]
                return float(outputs[0][0][0])
            except:
                # Return energy fallback on any error
                rms = np.sqrt(np.mean(audio_chunk ** 2)) if len(audio_chunk) > 0 else 0
                return 1.0 if rms > 0.03 else 0.0

    @staticmethod
    def pcm_to_wav_bytes(pcm_data: bytes, sample_rate: int = 16000, channels: int = 1) -> bytes:
        """Utility to pack raw PCM int16 frames into a standard WAV container."""
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wf:
            wf.setnchannels(channels)
            wf.setsampwidth(2)  # 16-bit
            wf.setframerate(sample_rate)
            wf.writeframes(pcm_data)
        return buffer.getvalue()
