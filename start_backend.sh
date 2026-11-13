#!/bin/bash
# =============================================================================
# AI Assistant Backend — Auto-restart launcher
# Uses llama-cpp-python (CPU-only, no Metal) to avoid SIGABRT on Apple Silicon
# =============================================================================

cd "$(dirname "$0")/python_backend"
source venv/bin/activate

# Allow hardware acceleration (Metal on Apple Silicon) by default
# Set KRUBOO_FORCE_CPU=1 if CPU-only mode is explicitly desired
if [ "$KRUBOO_FORCE_CPU" = "1" ]; then
    export LLAMA_NO_METAL=1
    export GGML_NO_METAL=1
    export GPT4ALL_BACKEND=cpu
    echo "=== AI Assistant Backend (CPU Mode) ==="
else
    echo "=== AI Assistant Backend (Hardware Accelerated) ==="
fi

RESTART_COUNT=0

while true; do
    echo "[$(date '+%H:%M:%S')] Starting server (attempt #$((RESTART_COUNT + 1)))..."
    python main.py
    EXIT_CODE=$?
    RESTART_COUNT=$((RESTART_COUNT + 1))
    echo "[$(date '+%H:%M:%S')] Server exited (code=$EXIT_CODE). Restarting in 3s..."
    sleep 3
done
