# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for the Kruboo backend.
#
# Build from inside python_backend/ with:
#   pyinstaller --noconfirm backend.spec
# Output: dist/kruboo_backend/ (a folder build, which starts faster than one file).
# The MCP connector has its own spec (mcp_server.spec) and environment, because the
# MCP SDK needs newer FastAPI/Starlette versions than the backend is pinned to.
#
# Normally run by electron_app/scripts/build_backend.sh, which installs
# requirements_desktop.txt and downloads the Vosk speech model first.

import importlib.util
import os

from PyInstaller.utils.hooks import collect_all


def collect_optional(package):
    """collect_all() for packages that may not be installed (optional features)."""
    if importlib.util.find_spec(package) is None:
        print(f"[backend.spec] {package} not installed; skipping")
        return [], [], []
    return collect_all(package)


datas = [
    ('assets', 'assets'),     # silero_vad.onnx, default avatar and pet images
    ('locales', 'locales'),   # intent phrases, read via paths relative to the bundle
]
binaries = []
hiddenimports = [
    'uvicorn.logging', 'uvicorn.loops.auto', 'uvicorn.protocols.http.auto',
    'uvicorn.protocols.websockets.auto', 'uvicorn.lifespan.on',
    'python_multipart', 'multipart',
]

VOSK_MODEL = 'vosk-model-small-en-us-0.15'
if os.path.isdir(VOSK_MODEL):
    datas.append((VOSK_MODEL, VOSK_MODEL))
else:
    print(f"[backend.spec] WARNING: {VOSK_MODEL}/ not found; offline speech-to-text will be unavailable")

for pkg in ['vosk', 'zeroconf', 'onnxruntime', 'sentence_transformers',
            'trafilatura', 'justext', 'ddgs', 'gtts',
            # optional features
            'llama_cpp', 'piper', 'sinlingua', 'playwright', 'pyautogui']:
    d, b, h = collect_optional(pkg)
    datas += d
    binaries += b
    hiddenimports += h


a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'IPython', 'jupyter', 'pytest'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='kruboo_backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,  # Electron hides it and reads stdout/stderr
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='kruboo_backend',
)

