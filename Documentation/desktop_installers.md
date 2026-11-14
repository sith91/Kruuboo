# 📦 Desktop Installers (macOS, Windows, Linux)

Kruboo ships as one installer per platform. The installer contains the Electron app, the
Python backend (as a standalone executable, so users don't need Python) and the MCP connector.

| Platform | Installer | Built on |
|---|---|---|
| macOS (Apple Silicon) | `Kruboo-<version>-arm64.dmg` | a Mac with Apple Silicon |
| macOS (Intel) | `Kruboo-<version>.dmg` | an Intel Mac |
| Windows 10/11 | `Kruboo Setup <version>.exe` | Windows |
| Linux | `.AppImage` (any distro), `.deb` (Ubuntu/Debian), `.rpm` (Fedora/openSUSE) | Linux |

Each installer has to be built **on its own OS**: PyInstaller can't cross-compile the backend.
The easiest way to get all of them is GitHub Actions, which builds on all four kinds of machine.

## Option 1: Build everything with GitHub Actions (recommended)

1. Push a version tag:
   ```bash
   git tag v0.7.0
   git push origin v0.7.0
   ```
   Tags like `Kruuboo-0.7` work too.
2. The **Build installers** workflow builds on macOS (Apple Silicon and Intel), Windows and
   Linux, then creates a GitHub release with every installer attached. The tag sets the app
   version.

To build without making a release, open **Actions → Build installers → Run workflow**. The
installers are attached to the run as downloadable artifacts.

## Option 2: Build on your own machine

You need Node.js 20+, Python 3.11, Git and about 10 GB of free disk space. On Windows, run the
commands in **Git Bash** (installed with Git for Windows).

```bash
cd electron_app
npm ci
```

Then build for the OS you're on:

```bash
npm run dist:mac      # on a Mac
npm run dist:win      # on Windows (Git Bash)
npm run dist:linux    # on Linux
```

The build uses `python3` (`python` on Windows). If that isn't Python 3.11, point it at the right
interpreter first, e.g. `export PYTHON_BIN=python3.11`, or on Windows
`export PYTHON_BIN="/c/Users/<you>/AppData/Local/Programs/Python/Python311/python.exe"`.
On Linux, building the `.rpm` also needs `rpmbuild` (`sudo apt install rpm` on Ubuntu).

The installers appear in `electron_app/dist/`. The first build takes 10–15 minutes; most of it
is downloading and bundling PyTorch.

### What the build does

1. `scripts/build_backend.sh` creates a clean Python environment, installs
   `python_backend/requirements_desktop.txt` (CPU-only PyTorch), downloads the offline Vosk
   speech model and builds `kruboo_backend` with PyInstaller (`backend.spec`).
2. It builds the MCP connector `kruboo_mcp` in a second environment (`mcp_server.spec`).
3. Both land in `electron_app/resources/`, and electron-builder packs them into the installer.

## Installing

- **macOS:** open the `.dmg` and drag Kruboo to Applications. Builds without an Apple Developer
  signature are blocked on first launch: right-click Kruboo in Applications → **Open** → **Open**.
  If macOS says the app "is damaged", run `xattr -dr com.apple.quarantine /Applications/Kruboo.app`.
- **Windows:** run `Kruboo Setup <version>.exe`. Unsigned builds show a SmartScreen warning:
  click **More info → Run anyway**.
- **Linux:** for the AppImage, `chmod +x Kruboo-*.AppImage` and run it. For Debian/Ubuntu,
  `sudo apt install ./kruboo-ai-assistant_<version>_amd64.deb`. For Fedora,
  `sudo dnf install ./kruboo-ai-assistant-<version>.x86_64.rpm`.

## Where things are after installing

| | macOS | Windows | Linux |
|---|---|---|---|
| User data (memory, settings, uploads, models) | `~/Library/Application Support/Kruboo/backend` | `%APPDATA%\Kruboo\backend` | `~/.config/Kruboo/backend` |
| MCP connector | `/Applications/Kruboo.app/Contents/Resources/kruboo_mcp/kruboo_mcp` | `%LOCALAPPDATA%\Programs\Kruboo\resources\kruboo_mcp\kruboo_mcp.exe` | `/opt/Kruboo/resources/kruboo_mcp/kruboo_mcp` (.deb/.rpm) |

Uninstalling leaves the user data folder in place, so reinstalling keeps memory and settings.

To connect Claude Desktop, Cursor or other MCP apps, use the connector path above as the
`command` (see [MCP Connector](./mcp_connector.md)). With the AppImage the path changes on every
launch, so use the `.deb`/`.rpm`, or run the connector from source.

## Signing (optional, removes the security warnings)

Unsigned installers work, but macOS and Windows warn users on first launch.

- **macOS:** with an Apple Developer account ($99/year), export your "Developer ID Application"
  certificate as a `.p12` and add these repository secrets: `MAC_CERTIFICATE_P12_BASE64`
  (the file, base64-encoded), `MAC_CERTIFICATE_PASSWORD`, `APPLE_ID`,
  `APPLE_APP_SPECIFIC_PASSWORD` and `APPLE_TEAM_ID`. The workflow signs and notarizes when
  they're present.
- **Windows:** a code-signing certificate removes the SmartScreen warning. See electron-builder's
  [Windows code signing guide](https://www.electron.build/code-signing-win).

## Troubleshooting

- **"Backend Missing" when launching:** the backend wasn't built before packaging. Run
  `npm run build-backend`, then package again.
- **The backend's log:** start Kruboo from a terminal to see `[Backend]` lines (macOS:
  `/Applications/Kruboo.app/Contents/MacOS/Kruboo`; Linux: `kruboo-ai-assistant`).
- **Installer size:** about 500–650 MB, mostly PyTorch (used for semantic memory search).
