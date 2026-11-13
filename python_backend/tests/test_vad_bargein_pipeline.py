import sys
import os
import time
import numpy as np

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from tools.streaming_vad import SileroVADStream
from tools.piper_tts import PiperTTSEngine, SentenceStreamBuffer

def test_silero_vad_speed():
    print("\n--- 1. Testing Silero VAD Frame Speed ---")
    vad = SileroVADStream()
    
    # 512 samples @ 16kHz is 32ms of audio
    dummy_frame = (np.random.randn(512) * 2000).astype(np.int16).tobytes()
    
    times = []
    for _ in range(50):
        t0 = time.perf_counter()
        event, speech_bytes, prob = vad.process_chunk(dummy_frame)
        times.append((time.perf_counter() - t0) * 1000)
        
    avg_time = sum(times) / len(times)
    max_time = max(times)
    print(f"Average VAD chunk inference time: {avg_time:.2f} ms")
    print(f"Max VAD chunk inference time: {max_time:.2f} ms")
    assert avg_time < 15.0, f"VAD too slow! {avg_time}ms > 15ms"
    print("✅ Silero VAD speed test passed!")

def test_piper_streaming_tts():
    print("\n--- 2. Testing Piper TTS Time-to-First-Audio (TTFA) ---")
    tts = PiperTTSEngine.get_instance()
    assert tts.is_available, "Piper TTS must be available!"

    buffer = SentenceStreamBuffer()
    tokens = [
        "I ", "can ", "hear ", "you ", "clearly! ",
        "The ", "response ", "is ", "streamed ", "immediately ", "with ", "zero ", "delay."
    ]

    t_start = time.perf_counter()
    first_chunk_latency = None
    chunks_generated = 0

    for token in tokens:
        clauses = buffer.add_token(token)
        for clause in clauses:
            t0 = time.perf_counter()
            wav = tts.synthesize_wav(clause)
            if first_chunk_latency is None:
                first_chunk_latency = (time.perf_counter() - t_start) * 1000
            chunks_generated += 1
            print(f"Generated audio for '{clause}' in {(time.perf_counter() - t0)*1000:.1f}ms ({len(wav)} bytes)")

    rem = buffer.flush()
    if rem:
        t0 = time.perf_counter()
        wav = tts.synthesize_wav(rem)
        chunks_generated += 1
        print(f"Generated audio for remainder '{rem}' in {(time.perf_counter() - t0)*1000:.1f}ms ({len(wav)} bytes)")

    total_time = (time.perf_counter() - t_start) * 1000
    print(f"First Chunk TTFA: {first_chunk_latency:.1f} ms")
    print(f"Total Pipeline Time: {total_time:.1f} ms")
    print(f"Total Chunks: {chunks_generated}")
    assert first_chunk_latency < 200.0, f"TTFA too high! {first_chunk_latency}ms > 200ms"
    print("✅ Piper TTS Streaming test passed!")

if __name__ == "__main__":
    test_silero_vad_speed()
    test_piper_streaming_tts()
    print("\n🎉 ALL PHASE 1 VOICE BENCHMARKS PASSED SUCCESSFULLY!")
