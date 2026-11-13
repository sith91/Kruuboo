import os
import sys
import threading
import platform
from pathlib import Path

# Allow Metal acceleration on macOS Darwin by default, only force CPU if specified
if os.getenv("KRUBOO_FORCE_CPU") == "1":
    os.environ["LLAMA_NO_METAL"] = "1"
    os.environ["GGML_NO_METAL"] = "1"

# Candidate model paths across desktop and mobile filesystems
def _get_candidate_model_paths():
    candidates = []
    # 1. Standard user cache directory
    candidates.append(Path.home() / ".cache" / "gpt4all" / "Phi-3-mini-4k-instruct.Q4_0.gguf")
    candidates.append(Path.home() / ".cache" / "gpt4all" / "mistral-7b-instruct-v0.1.Q4_0.gguf")
    
    # 2. Android App storage / external storage directories
    for env_key in ["EXTERNAL_STORAGE", "ANDROID_DATA", "HOME"]:
        base = os.getenv(env_key)
        if base:
            candidates.append(Path(base) / "models" / "Phi-3-mini-4k-instruct.Q4_0.gguf")
            candidates.append(Path(base) / "models" / "mistral-7b-instruct-v0.1.Q4_0.gguf")
            
    return candidates

class LocalLLM:
    """
    On-device local LLM engine with dynamic hardware acceleration and graceful CPU fallback.
    """
    _model = None
    _model_path = None
    _lock = threading.Lock()
    _inference_lock = threading.Lock()

    @classmethod
    def get_model(cls):
        with cls._lock:
            if cls._model is not None:
                return cls._model

            # Pick best available model
            model_path = None
            for cand in _get_candidate_model_paths():
                if cand.exists() and cand.is_file():
                    model_path = str(cand)
                    break

            if not model_path:
                print("[LocalLLM] No GGUF model found. LLM will be offline.")
                return None

            try:
                from llama_cpp import Llama
                cpu_cores = os.cpu_count() or 4
                optimal_threads = max(2, min(8, cpu_cores - 1 if cpu_cores > 2 else cpu_cores))
                is_apple_silicon = (sys.platform == "darwin" and platform.machine() in ("arm64", "aarch64"))
                force_cpu = os.getenv("KRUBOO_FORCE_CPU") == "1"

                # Try Metal GPU on Apple Silicon macOS
                if is_apple_silicon and not force_cpu:
                    try:
                        print(f"[LocalLLM] Loading {os.path.basename(model_path)} with Apple Silicon Metal GPU acceleration...")
                        cls._model = Llama(
                            model_path=model_path,
                            n_ctx=2048,
                            n_threads=optimal_threads,
                            n_gpu_layers=-1,
                            verbose=False,
                        )
                        cls._model_path = model_path
                        print(f"[LocalLLM] Model loaded with Metal GPU: {os.path.basename(model_path)}")
                        return cls._model
                    except Exception as gpu_err:
                        print(f"[LocalLLM] GPU offloading unavailable ({gpu_err}), falling back to CPU...")

                # CPU Mode
                print(f"[LocalLLM] Loading {os.path.basename(model_path)} (CPU mode, {optimal_threads} threads)...")
                cls._model = Llama(
                    model_path=model_path,
                    n_ctx=2048,
                    n_threads=optimal_threads,
                    n_gpu_layers=0,
                    verbose=False,
                )
                cls._model_path = model_path
                print(f"[LocalLLM] Model loaded on CPU: {os.path.basename(model_path)}")
            except Exception as e:
                print(f"[LocalLLM] Failed to load model: {e}")
                cls._model = None

            return cls._model

    @classmethod
    def generate_response(cls, prompt: str, model_name: str = "llama-3") -> str:
        model = cls.get_model()
        if not model:
            return "I'm running in offline mode. Please configure an API key in Settings for full AI responses."
        with cls._inference_lock:
            try:
                result = model(prompt, max_tokens=512, stop=["<|user|>", "<|end|>", "<|system|>", "User:", "user:", "Assistant:", "assistant:"], echo=False)
                return result["choices"][0]["text"].strip()
            except Exception as e:
                return f"LLM Error: {e}"

    @classmethod
    def generate_stream(cls, prompt: str, model_name: str = "llama-3"):
        model = cls.get_model()
        if not model:
            yield "I'm running in offline mode. Please configure an API key in Settings for full AI responses."
            return
        with cls._inference_lock:
            try:
                for chunk in model(
                    prompt,
                    max_tokens=512,
                    stop=["<|user|>", "<|end|>", "<|system|>", "User:", "user:", "Assistant:", "assistant:"],
                    stream=True,
                    echo=False,
                ):
                    token = chunk["choices"][0]["text"]
                    if token:
                        yield token
            except Exception as e:
                yield f"Stream Error: {e}"
