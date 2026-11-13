# Dynamic Application Discovery & Universal UI Automation

## 📌 Overview

The **Dynamic Application Discovery & Universal UI Automation Engine** (`app_discovery.py`) allows Kruboo to automatically index all software installed on the host operating system, resolve user requests across varying spoken aliases, execute category-tailored GUI automations, and fall back to internet searches on the default browser whenever a requested application is not installed.

```mermaid
flowchart TD
    A[User Voice/Text Command] --> B[IntentParser + STT Normalization]
    B --> C{Application Discovery Engine}
    
    C -->|App Found & Installed| D[Classify App Category]
    C -->|App Not Installed| E[Default Browser Web Search Fallback]
    
    D --> F[1. Browser Automation]
    D --> G[2. Messaging & Chat Automation]
    D --> H[3. Music & Media Playback]
    D --> I[4. Notes & Documents Automation]
    D --> J[5. Developer & Terminal Automation]
    D --> K[6. Generic Window Focus & Keystrokes]
    
    E --> L[Launch Default Browser with Google Query]
```

---

## 🔍 1. Dynamic OS-Level Application Discovery

Instead of maintaining rigid, hardcoded lists of applications, Kruboo dynamically queries the host operating system filesystem and registries to discover installed software on demand:

- **macOS**:
  - Scans `/Applications`, `/System/Applications`, `/System/Applications/Utilities`, `/Applications/Utilities`, and `~/Applications`.
  - Discovers all `.app` bundles (e.g., *Antigravity, Safari, Chrome, WhatsApp, Telegram, Slack, Claude, Pages, Figma, Xcode, etc.*).
- **Windows**:
  - Scans `Program Files`, `Program Files (x86)`, and `~/AppData/Local/Programs`.
  - Filters out helpers, uninstallation binaries, and crash reporters to register genuine executable applications.
- **Linux**:
  - Scans standard XDG application definitions in `/usr/share/applications` and `~/.local/share/applications`.

---

## 🎯 2. Intelligent Application Resolution Engine

User voice commands often use shorthand names, colloquial variations, or mispronounced phonetics. Kruboo resolves target applications using a prioritized multi-tier matching strategy:

1. **Exact Match**: Matches identical application names (case-insensitive).
2. **Standard Alias Mapping**:
   - `code` / `vscode` $\rightarrow$ `Visual Studio Code`
   - `chrome` $\rightarrow$ `Google Chrome`
   - `terminal` $\rightarrow$ `Terminal` / `iTerm`
   - `notes` $\rightarrow$ `Notes` / `Apple Notes`
   - `music` $\rightarrow$ `Apple Music` / `Spotify`
   - `imessage` / `sms` / `text` $\rightarrow$ `Messages`
   - `antigravity` $\rightarrow$ `Antigravity IDE` / `Antigravity`
3. **Word-Boundary Token Matching**: Matches distinct words in application titles (e.g. `"Word"` matches `"Microsoft Word"` but correctly rejects `"Passwords"`).
4. **Prefix & Length-Guarded Substring Matching**: Matches beginning prefixes for applications with lengthy names.
5. **Strict Fuzzy Matching**: Uses sequence similarity with a high threshold ($\ge 0.75$) to handle minor transcription typos without false positives.

---

## ⚡ 3. Category-Specific UI Automation Pipelines

When an application is resolved, Kruboo classifies it into an automation category and applies tailored UI automation:

### 💬 Messaging Applications
- **WhatsApp**: Opens WhatsApp directly (`open -a WhatsApp`), triggers `Cmd + F` to search the recipient contact name, selects the chat via `Return`, and pastes/sends the message payload. If a phone number is provided, invokes `whatsapp://send?phone=<number>&text=<msg>`.
- **Apple Messages (iMessage / SMS)**: Invokes `Messages.app`, initiates a new conversation (`Cmd + N`), inputs the recipient, tabs into the text area, pastes the message, and sends.
- **Telegram**: Focuses Telegram, opens quick jump search (`Cmd + K`), matches the contact, and dispatches the message.
- **Slack**: Focuses Slack, triggers quick switcher (`Cmd + K`) for direct messages or channels, inputs text, and sends.
- **Viber**: Focuses Viber, searches contact via `Cmd + F`, and dispatches message.
- **Mail / Gmail**: Generates pre-filled outgoing message drafts with recipient, subject, and body.

### 🌐 Web Browsers (Safari, Chrome, Firefox, Brave, Arc)
- Directs searches into the designated browser:
  - If requested specifically (e.g., *"Search in Safari for hotels"*), opens explicitly with `open -a Safari <search_url>`.
  - Automatically formats query strings and cleans conversational lead-ins.

### 🎵 Music & Media (Spotify, Apple Music, YouTube Music)
- Directs search and playback triggers:
  - Spotify deep-links and AppleScript library search for Apple Music.
  - Media controls for next track, previous track, play, and pause.

### 📝 Notes & Document Editors (Apple Notes, TextEdit, Pages)
- Direct AppleScript note creation with automatic folder placement and formatting.

### 🛠 Developer Workspaces (Google Antigravity, VS Code, Terminal)
- Directory creation, workspace project bootstrapping, and terminal focus.

### 🖥 Generic Applications
- For any custom installed application (e.g., *Blender, Claude, Figma, Postman*), Kruboo brings the window to the front and injects user parameters or input.

---

## 🌐 4. Default Browser Web Search Fallback

If an application is **NOT installed** on the machine:
1. Kruboo verifies that the application does not exist in the local application index.
2. Kruboo constructs a Google search query combining the application name and the requested task.
3. Kruboo opens the search URL on your **default internet browser** (`open <search_url>`).
4. Kruboo announces:
   > *"'{app_name}' is not installed on your computer. Searching the web for '{query}' in your browser instead."*

---

## 🔐 5. macOS Permissions & Accessibility Setup

To allow Kruboo to dispatch automated keystrokes (`Cmd + F`, selecting contacts, switching windows, and pressing Send), macOS requires Accessibility and Automation permissions:

1. Open **System Settings** $\rightarrow$ **Privacy & Security** $\rightarrow$ **Accessibility**.
2. Toggle **ON** for **Kruboo** / **Electron** / **Terminal**.
3. Open **Privacy & Security** $\rightarrow$ **Automation**.
4. Allow controlling **System Events**, **WhatsApp**, **Messages**, **Music**, and **Finder**.

---

## 📂 6. Codebase Reference

- **Dynamic Discovery Engine**: [`python_backend/tools/app_discovery.py`](file:///Users/sithija/.gemini/antigravity/scratch/ai_assistant/python_backend/tools/app_discovery.py)
- **System Tools & Fallback Handlers**: [`python_backend/tools/system_tools.py`](file:///Users/sithija/.gemini/antigravity/scratch/ai_assistant/python_backend/tools/system_tools.py)
- **Intent Parser & Dynamic App Hook**: [`python_backend/agents/intent_parser.py`](file:///Users/sithija/.gemini/antigravity/scratch/ai_assistant/python_backend/agents/intent_parser.py)
- **Desktop Agent Actions**: [`python_backend/plugins/desktop_agent.py`](file:///Users/sithija/.gemini/antigravity/scratch/ai_assistant/python_backend/plugins/desktop_agent.py)
