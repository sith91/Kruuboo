import os
import sys
import json
import threading
import subprocess
import platform
from pathlib import Path

# Allow Metal acceleration by default on macOS unless explicitly disabled
if os.getenv("KRUBOO_FORCE_CPU") == "1":
    os.environ["LLAMA_NO_METAL"] = "1"
    os.environ["GGML_NO_METAL"] = "1"

# ── Paths ────────────────────────────────────────────────────────────────────
LITERT_MODEL_DIR = os.path.expanduser("~/.cache/litert-lm")

def get_litert_model_path():
    """Find any downloaded .litertlm model in the cache directory."""
    if os.path.exists(LITERT_MODEL_DIR):
        for f in os.listdir(LITERT_MODEL_DIR):
            if f.endswith(".litertlm") and not f.endswith(".downloading"):
                p = os.path.join(LITERT_MODEL_DIR, f)
                if os.path.getsize(p) > 10_000_000:
                    return p
    return os.path.join(LITERT_MODEL_DIR, "gemma-2-2b-it.litertlm")

LITERT_MODEL_PATH = get_litert_model_path()
LITERT_VENV_PYTHON = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "venv_litert", "bin", "python3"
)
LITERT_SERVER_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "litert_server.py")

# Legacy GGUF paths (fallback)
DEFAULT_MODEL_PATH = str(Path.home() / ".cache" / "gpt4all" / "Phi-3-mini-4k-instruct.Q4_0.gguf")
FALLBACK_MODEL_PATH = str(Path.home() / ".cache" / "gpt4all" / "mistral-7b-instruct-v0.1.Q4_0.gguf")

# ── Which engine is active ──────────────────────────────────────────────────
_ENGINE_LITERT = "litert"
_ENGINE_LLAMACPP = "llamacpp"
_ENGINE_OFFLINE = "offline"


class LocalLLM:
    """
    Local LLM with two backends:
      1. LiteRT-LM (Gemma 2B, via Python 3.11 subprocess) — preferred
      2. llama-cpp-python (Phi-3/Mistral GGUF, Metal GPU or CPU) — fallback
    """
    _engine_type = None
    _lock = threading.Lock()
    _inference_lock = threading.Lock()

    # -- LiteRT subprocess state --
    _litert_process = None
    _litert_ready = False

    # -- llama-cpp state --
    _llama_model = None

    @classmethod
    def _detect_engine(cls):
        """Determine which engine to use."""
        if cls._engine_type is not None:
            return cls._engine_type

        # 1. Try LiteRT-LM
        model_path = get_litert_model_path()
        if os.path.exists(model_path) and os.path.exists(LITERT_VENV_PYTHON):
            cls._engine_type = _ENGINE_LITERT
            print(f"[LocalLLM] Using LiteRT-LM engine ({os.path.basename(model_path)})")
            return cls._engine_type

        # 2. Try llama-cpp
        gguf_path = DEFAULT_MODEL_PATH if os.path.exists(DEFAULT_MODEL_PATH) else \
                    FALLBACK_MODEL_PATH if os.path.exists(FALLBACK_MODEL_PATH) else None
        if gguf_path:
            cls._engine_type = _ENGINE_LLAMACPP
            print(f"[LocalLLM] Using llama-cpp fallback ({os.path.basename(gguf_path)})")
            return cls._engine_type

        cls._engine_type = _ENGINE_OFFLINE
        print("[LocalLLM] No local model available. LLM will be offline.")
        return cls._engine_type

    # ═══════════════════════════════════════════════════════════════════════
    # LiteRT-LM Subprocess Management
    # ═══════════════════════════════════════════════════════════════════════

    @classmethod
    def _ensure_litert_process(cls):
        """Start the LiteRT subprocess if not already running."""
        if cls._litert_process is not None and cls._litert_process.poll() is None:
            return True  # Already running

        try:
            model_path = get_litert_model_path()
            print(f"[LocalLLM] Starting LiteRT-LM subprocess with {model_path}...")
            cls._litert_process = subprocess.Popen(
                [LITERT_VENV_PYTHON, LITERT_SERVER_SCRIPT, model_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,  # Line-buffered
            )

            # Wait for "ready" message
            for _ in range(60):  # Up to 60 lines of output waiting for ready
                line = cls._litert_process.stdout.readline()
                if not line:
                    break
                try:
                    msg = json.loads(line.strip())
                    if msg.get("type") == "ready":
                        cls._litert_ready = True
                        print(f"[LocalLLM] LiteRT-LM subprocess ready: {msg.get('message')}")
                        return True
                    elif msg.get("type") == "error":
                        print(f"[LocalLLM] LiteRT-LM error: {msg.get('message')}")
                        cls._kill_litert()
                        return False
                    elif msg.get("type") == "status":
                        print(f"[LocalLLM] LiteRT-LM: {msg.get('message')}")
                except json.JSONDecodeError:
                    continue

            print("[LocalLLM] LiteRT-LM subprocess failed to become ready")
            cls._kill_litert()
            return False

        except Exception as e:
            print(f"[LocalLLM] Failed to start LiteRT subprocess: {e}")
            cls._litert_process = None
            return False

    @classmethod
    def _kill_litert(cls):
        """Kill the LiteRT subprocess."""
        if cls._litert_process:
            try:
                cls._litert_process.kill()
            except:
                pass
            cls._litert_process = None
            cls._litert_ready = False

    @classmethod
    def _litert_send(cls, msg):
        """Send a JSON message to the LiteRT subprocess."""
        if cls._litert_process and cls._litert_process.poll() is None:
            cls._litert_process.stdin.write(json.dumps(msg) + "\n")
            cls._litert_process.stdin.flush()

    @classmethod
    def _litert_read_line(cls):
        """Read a single JSON response line from the LiteRT subprocess."""
        if cls._litert_process and cls._litert_process.poll() is None:
            line = cls._litert_process.stdout.readline()
            if line:
                try:
                    return json.loads(line.strip())
                except json.JSONDecodeError:
                    return None
        return None

    # ═══════════════════════════════════════════════════════════════════════
    # llama-cpp Fallback (Hardware Accelerated with Graceful Fallback)
    # ═══════════════════════════════════════════════════════════════════════

    @classmethod
    def _get_llama_model(cls):
        """Load the llama-cpp-python model (lazy, singleton) with GPU acceleration."""
        if cls._llama_model is not None:
            return cls._llama_model

        model_path = DEFAULT_MODEL_PATH if os.path.exists(DEFAULT_MODEL_PATH) else \
                     FALLBACK_MODEL_PATH if os.path.exists(FALLBACK_MODEL_PATH) else None

        if not model_path:
            return None

        try:
            from llama_cpp import Llama
            cpu_cores = os.cpu_count() or 4
            optimal_threads = max(2, min(8, cpu_cores - 1 if cpu_cores > 2 else cpu_cores))
            is_apple_silicon = (sys.platform == "darwin" and platform.machine() in ("arm64", "aarch64"))
            force_cpu = os.getenv("KRUBOO_FORCE_CPU") == "1"

            # Attempt 1: Metal GPU acceleration on Apple Silicon macOS
            if is_apple_silicon and not force_cpu:
                try:
                    print(f"[LocalLLM] Loading {os.path.basename(model_path)} with Apple Silicon Metal GPU acceleration...")
                    cls._llama_model = Llama(
                        model_path=model_path,
                        n_ctx=4096,  # 4k context window for Phi-3 / Mistral
                        n_threads=optimal_threads,
                        n_gpu_layers=-1,  # Offload all layers to Metal GPU
                        verbose=False,
                    )
                    print(f"[LocalLLM] Model loaded with Metal GPU: {os.path.basename(model_path)}")
                    return cls._llama_model
                except Exception as gpu_err:
                    print(f"[LocalLLM] Metal GPU offloading unavailable ({gpu_err}), falling back to CPU mode...")

            # Attempt 2: Optimized CPU mode
            print(f"[LocalLLM] Loading {os.path.basename(model_path)} (CPU mode, {optimal_threads} threads)...")
            cls._llama_model = Llama(
                model_path=model_path,
                n_ctx=4096,  # 4k context window
                n_threads=optimal_threads,
                n_gpu_layers=0,
                verbose=False,
            )
            print(f"[LocalLLM] Model loaded on CPU: {os.path.basename(model_path)}")
        except Exception as e:
            print(f"[LocalLLM] Failed to load llama-cpp model: {e}")
            cls._llama_model = None

        return cls._llama_model

    # ═══════════════════════════════════════════════════════════════════════
    # Public API
    # ═══════════════════════════════════════════════════════════════════════

    @classmethod
    def generate_response(cls, prompt, model_name="gemma", system_prompt="", messages=None, query=""):
        """Generate a full response (non-streaming)."""
        with cls._lock:
            engine = cls._detect_engine()

        if engine == _ENGINE_OFFLINE:
            return "I'm running in offline mode. Please configure an API key in Settings for full AI responses."

        # Collect streamed tokens into a single string
        tokens = list(cls.generate_stream(prompt, model_name=model_name, system_prompt=system_prompt, messages=messages, query=query))
        return "".join(tokens)

    @classmethod
    def generate_stream(cls, prompt, model_name="gemma", system_prompt="", messages=None, query=""):
        """Generate a streaming response (yields token strings)."""
        with cls._lock:
            engine = cls._detect_engine()

        if engine == _ENGINE_OFFLINE:
            yield "I'm running in offline mode. Please configure an API key in Settings for full AI responses."
            return

        if engine == _ENGINE_LITERT:
            yield from cls._litert_stream(prompt, system_prompt=system_prompt, messages=messages, query=query)
        else:
            yield from cls._llamacpp_stream(prompt)

    @classmethod
    def _litert_stream(cls, prompt, system_prompt="", messages=None, query=""):
        """Stream tokens from LiteRT-LM subprocess."""
        with cls._inference_lock:
            if not cls._ensure_litert_process():
                # Fallback to llama-cpp if LiteRT fails to start
                print("[LocalLLM] LiteRT failed, falling back to llama-cpp")
                cls._engine_type = _ENGINE_LLAMACPP
                yield from cls._llamacpp_stream(prompt)
                return

            cls._litert_send({
                "type": "generate",
                "prompt": prompt,
                "query": query,
                "system": system_prompt,
                "messages": messages,
                "max_tokens": 512,
            })

            # Read tokens until "done"
            while True:
                msg = cls._litert_read_line()
                if msg is None:
                    # Process died or EOF
                    cls._kill_litert()
                    yield "[LiteRT-LM process terminated unexpectedly]"
                    return

                msg_type = msg.get("type")
                if msg_type == "token":
                    text = msg.get("text", "")
                    if text:
                        yield text
                elif msg_type == "done":
                    return
                elif msg_type == "error":
                    yield f"[LLM Error: {msg.get('message', 'unknown')}]"
                    return

    @classmethod
    def _llamacpp_stream(cls, prompt):
        """Stream tokens from llama-cpp-python (fallback)."""
        model = cls._get_llama_model()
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

    @classmethod
    def get_engine_info(cls):
        """Return info about which engine is active."""
        with cls._lock:
            engine = cls._detect_engine()
        model_path = get_litert_model_path()
        return {
            "engine": engine,
            "litert_available": os.path.exists(model_path),
            "litert_model_path": model_path,
            "litert_venv_available": os.path.exists(LITERT_VENV_PYTHON),
            "gguf_available": os.path.exists(DEFAULT_MODEL_PATH) or os.path.exists(FALLBACK_MODEL_PATH),
        }
