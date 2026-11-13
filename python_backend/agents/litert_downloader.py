"""
LiteRT-LM Model Downloader
Downloads Gemma 2 2B-IT model from HuggingFace for local inference.
"""
import os
import sys
import urllib.request
import json

MODEL_DIR = os.path.expanduser("~/.cache/litert-lm")
DEFAULT_MODEL_NAME = "gemma-2-2b-it"

# HuggingFace repository candidates for Gemma LiteRT models
HF_REPOS = [
    "litert-community/gemma-2-2b-it-litert-lm",
    "google/gemma-2-2b-it",
    "litert-community/gemma-2-2b-it-gpu-litert-lm",
]

def get_model_path():
    """Return the path where the model is/should be stored."""
    if os.path.exists(MODEL_DIR):
        for f in os.listdir(MODEL_DIR):
            if f.endswith(".litertlm") and not f.endswith(".downloading"):
                p = os.path.join(MODEL_DIR, f)
                if os.path.getsize(p) > 10_000_000:
                    return p
    return os.path.join(MODEL_DIR, f"{DEFAULT_MODEL_NAME}.litertlm")

def model_exists():
    """Check if the model is already downloaded."""
    path = get_model_path()
    return os.path.exists(path) and os.path.getsize(path) > 10_000_000  # >10MB sanity check

def _get_download_url():
    """Resolve the actual download URL from HuggingFace API."""
    preferred = [
        "gemma-2-2b-it-gpu.litertlm",
        "gemma-2-2b-it.litertlm",
        "gemma-2-2b-it-cpu.litertlm",
        "model.litertlm"
    ]
    
    for repo in HF_REPOS:
        try:
            api_url = f"https://huggingface.co/api/models/{repo}"
            req = urllib.request.Request(api_url, headers={"User-Agent": "Kruuboo/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
                siblings = data.get("siblings", [])
                filenames = [f.get("rfilename", "") for f in siblings]
                
                for pref in preferred:
                    if pref in filenames:
                        return f"https://huggingface.co/{repo}/resolve/main/{pref}"
                        
                for fname in filenames:
                    if fname.endswith(".litertlm"):
                        return f"https://huggingface.co/{repo}/resolve/main/{fname}"
        except Exception as e:
            print(f"[LiteRT Downloader] Query failed for {repo}: {e}")
            continue

    # Fallback to direct candidate URL
    return f"https://huggingface.co/{HF_REPOS[0]}/resolve/main/gemma-2-2b-it.litertlm"

def download_model(progress_callback=None):
    """
    Download the Gemma 2 2B model.
    progress_callback(downloaded_bytes, total_bytes) is called periodically.
    Returns the model path on success, None on failure.
    """
    if model_exists():
        p = get_model_path()
        print(f"[LiteRT Downloader] Model already exists at {p}")
        return p
    
    os.makedirs(MODEL_DIR, exist_ok=True)
    url = _get_download_url()
    dest = get_model_path()
    temp_dest = dest + ".downloading"
    
    print(f"[LiteRT Downloader] Downloading from: {url}")
    print(f"[LiteRT Downloader] Saving to: {dest}")
    
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Kruuboo/1.0"})
        with urllib.request.urlopen(req, timeout=30) as response:
            total = int(response.headers.get("Content-Length", 0))
            downloaded = 0
            chunk_size = 1024 * 256  # 256KB chunks
            
            with open(temp_dest, "wb") as f:
                while True:
                    chunk = response.read(chunk_size)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    
                    if progress_callback:
                        progress_callback(downloaded, total)
                    elif total > 0:
                        pct = (downloaded / total) * 100
                        mb_done = downloaded / (1024 * 1024)
                        mb_total = total / (1024 * 1024)
                        print(f"\r[LiteRT Downloader] {mb_done:.1f}/{mb_total:.1f} MB ({pct:.1f}%)", end="", flush=True)
            
            print()  # newline after progress
        
        # Rename temp file to final
        os.rename(temp_dest, dest)
        print(f"[LiteRT Downloader] Download complete: {dest}")
        return dest
        
    except Exception as e:
        print(f"\n[LiteRT Downloader] Download failed: {e}")
        if os.path.exists(temp_dest):
            os.remove(temp_dest)
        return None

if __name__ == "__main__":
    if model_exists():
        print(f"Model already downloaded: {get_model_path()}")
    else:
        print(f"Starting Gemma 2 2B-IT download...")
        result = download_model()
        sys.exit(0 if result else 1)
