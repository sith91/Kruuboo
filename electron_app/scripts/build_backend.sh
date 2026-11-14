#!/usr/bin/env bash
# Builds the Python backend and the MCP connector into standalone executables and
# places them where electron-builder picks them up:
#   electron_app/resources/kruboo_backend/   (folder)
#   electron_app/resources/kruboo_mcp/       (single executable)
#
# Run on the OS you are building the installer for (PyInstaller can't cross-compile):
#   macOS / Linux:  bash electron_app/scripts/build_backend.sh
#   Windows:        run the same command in Git Bash
# Needs Python 3.11 (set PYTHON_BIN to choose the interpreter) and internet access.

set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
REPO_ROOT=$(cd "$SCRIPT_DIR/../.." && pwd)
ELECTRON_DIR="$REPO_ROOT/electron_app"
PYTHON_DIR="$REPO_ROOT/python_backend"
RESOURCES_DIR="$ELECTRON_DIR/resources"

case "$(uname -s)" in
  Darwin) OS=mac ;;
  Linux) OS=linux ;;
  MINGW*|MSYS*|CYGWIN*) OS=win ;;
  *) echo "Unsupported OS: $(uname -s)"; exit 1 ;;
esac
ARCH=$(uname -m)
EXE_SUFFIX=""; [ "$OS" = win ] && EXE_SUFFIX=".exe"
# On Windows, "python3" is often the Microsoft Store placeholder; python.org installs "python".
if [ "$OS" = win ]; then PYTHON=${PYTHON_BIN:-python}; else PYTHON=${PYTHON_BIN:-python3}; fi

echo "=== Building Kruboo backend for $OS/$ARCH with $($PYTHON --version) ==="
cd "$PYTHON_DIR"

# Fresh virtual environment so only the declared dependencies get bundled.
make_venv() {
  rm -rf "$1"
  "$PYTHON" -m venv "$1"
  if [ "$OS" = win ]; then VENV_PY="$1/Scripts/python.exe"; else VENV_PY="$1/bin/python"; fi
  "$VENV_PY" -m pip install --quiet --upgrade pip
}

# ── 1. Backend dependencies ────────────────────────────────────────────────
make_venv .venv-build
BACKEND_PY=$VENV_PY

# PyTorch: CPU-only builds keep the installer small (no CUDA). Intel Macs only
# have wheels up to torch 2.2.2.
if [ "$OS" = mac ] && [ "$ARCH" = x86_64 ]; then
  "$BACKEND_PY" -m pip install --quiet "torch==2.2.2"
elif [ "$OS" = mac ]; then
  "$BACKEND_PY" -m pip install --quiet "torch==2.8.0"
else
  "$BACKEND_PY" -m pip install --quiet "torch==2.8.0" --index-url https://download.pytorch.org/whl/cpu
fi
grep -v '^torch==' requirements_desktop.txt > .requirements_build.txt
"$BACKEND_PY" -m pip install --quiet -r .requirements_build.txt
rm -f .requirements_build.txt

# ── 2. Offline speech-to-text model (bundled into the app) ────────────────
VOSK_MODEL=vosk-model-small-en-us-0.15
if [ ! -d "$VOSK_MODEL" ]; then
  echo "Downloading $VOSK_MODEL..."
  curl -fsSL -o vosk.zip "https://alphacephei.com/vosk/models/$VOSK_MODEL.zip"
  "$BACKEND_PY" -c "import zipfile; zipfile.ZipFile('vosk.zip').extractall('.')"
  rm -f vosk.zip
fi

# ── 3. Build the backend ───────────────────────────────────────────────────
"$BACKEND_PY" -m PyInstaller --noconfirm --clean backend.spec

# ── 4. Build the MCP connector (its own environment: newer FastAPI/Starlette) ──
make_venv .venv-build-mcp
"$VENV_PY" -m pip install --quiet -r requirements_mcp.txt "pyinstaller>=6.10"
"$VENV_PY" -m PyInstaller --noconfirm --clean mcp_server.spec

# ── 5. Hand the results to Electron ────────────────────────────────────────
rm -rf "$RESOURCES_DIR/kruboo_backend" "$RESOURCES_DIR/kruboo_mcp"
mkdir -p "$RESOURCES_DIR/kruboo_mcp"
cp -R dist/kruboo_backend "$RESOURCES_DIR/kruboo_backend"
cp "dist/kruboo_mcp$EXE_SUFFIX" "$RESOURCES_DIR/kruboo_mcp/"
if [ "$OS" != win ]; then
  chmod +x "$RESOURCES_DIR/kruboo_backend/kruboo_backend" "$RESOURCES_DIR/kruboo_mcp/kruboo_mcp"
fi

echo "=== Done: backend and MCP connector are in $RESOURCES_DIR ==="
