"""Where Kruboo reads bundled files and writes user data.

Run from source, everything lives in python_backend/ as before.

In an installed app (the PyInstaller backend launched by Electron), the install
folder is read-only or shared between users: the macOS app bundle, Program Files
on Windows, and the AppImage on Linux. Electron passes KRUBOO_DATA_DIR (inside the
OS's per-user app-data folder), and the backend keeps its database, settings,
uploads and downloaded models there instead.
"""

import os
import shutil
import sys

# Root of the backend's read-only files: python_backend/ from source, or the
# PyInstaller bundle folder (sys._MEIPASS) in an installed app.
BUNDLE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def is_installed() -> bool:
    return bool(getattr(sys, "frozen", False))


def data_dir() -> str:
    """Writable folder for user data. The current directory once prepare_data_dir() has run."""
    return os.environ.get("KRUBOO_DATA_DIR") or os.getcwd()


def bundled(*parts: str) -> str:
    return os.path.join(BUNDLE_DIR, *parts)


def writable(*parts: str) -> str:
    """Path under the data folder, creating parent folders as needed."""
    path = os.path.join(data_dir(), *parts)
    os.makedirs(os.path.dirname(path) if os.path.splitext(path)[1] else path, exist_ok=True)
    return path


def prepare_data_dir() -> None:
    """Switch to the user data folder when one is configured.

    Much of the backend opens files by relative path (memory.db, .sync_config.json,
    assets/, notes/, workspace/), so changing the working directory moves all of it
    to a writable, per-user place. Default assets (avatar, pet images) are copied in
    on first run so the user can replace them.
    """
    target = os.environ.get("KRUBOO_DATA_DIR")
    if not target:
        return
    os.makedirs(target, exist_ok=True)
    src_assets = bundled("assets")
    if os.path.isdir(src_assets):
        for root, _dirs, files in os.walk(src_assets):
            rel = os.path.relpath(root, src_assets)
            for name in files:
                if name == "silero_vad.onnx":
                    continue  # read-only model, used from the bundle
                dest = os.path.join(target, "assets", rel, name)
                if not os.path.exists(dest):
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    shutil.copy2(os.path.join(root, name), dest)
    os.chdir(target)
