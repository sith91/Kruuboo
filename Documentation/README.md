# Kruboo AI Assistant - Desktop & Mobile

A modular, enterprise-grade AI assistant featuring an ultra-low-latency real-time voice pipeline (sub-300ms, Silero VAD + Piper ONNX TTS), autonomous browser automation (Playwright), cross-platform desktop OS management, compound app activity execution, and dual frontends (Electron for Desktop, Flutter with 3D VRM for Mobile).

---

## 📄 Project Documents & Architecture
| Document | Description |
|---|---|
| [kruboo_vision_and_embodiment.md](./kruboo_vision_and_embodiment.md) | 🌟 **Kruboo Vision**: The Face & Embodiment Layer for Modern LLMs & Ecosystem Comparison |
| [README.md](./README.md) | Setup and comprehensive feature overview (this file) |
| [dynamic_app_discovery_and_automation.md](./dynamic_app_discovery_and_automation.md) | ⚡ Dynamic app discovery, universal UI automation & web fallback |
| [flutter_app_README.md](./flutter_app_README.md) | 📱 Flutter mobile app guide (3D VRM, Floating Overlay & Android Intents) |
| [BUILD_APK.md](./BUILD_APK.md) | 📦 Android APK build instructions (Chaquopy + Foreground Service) |
| [ai_assistant_plan.md](./ai_assistant_plan.md) | Full multi-phase architecture and roadmap |
| [memory_manager_documentation.md](./memory_manager_documentation.md) | 🧠 SQLite memory, semantic RAG (`all-MiniLM-L6-v2`), and fact storage |
| [MR_HEADSET_ROADMAP.md](./MR_HEADSET_ROADMAP.md) | 🥽 Mixed Reality (Quest 3 / Vision Pro) integration roadmap |

---

## ⚡ Key Highlights & Capabilities

### 1. 🎙️ Sub-300ms Streaming Voice Pipeline (GPT Astra Competitor)
- **Silero VAD (`streaming_vad.py`)**: Sub-1ms continuous frame classification (**0.24 ms** average) with configurable speech thresholds and hangover frames.
- **Piper Neural TTS (`piper_tts.py`)**: Sub-100ms streaming text-to-speech (**141.6 ms** Time-To-First-Audio) with an intelligent `SentenceStreamBuffer` token accumulator.
- **Full-Duplex Barge-in & Interruption**: Instant cancellation of active speech playback and background LLM synthesis when user voice activity is detected over WebSockets.

### 2. 🌐 Intelligent Browser Automation Agent (`BrowserAgent`)
- **Playwright Chromium Engine**: Autonomous web browsing supporting text queries, CSS selector clicks, form inputs, navigation, and screenshots.
- **Booking.com Hotel Reservation Workflow**:
  - Automatically queries destination, parses live hotel listings, rates, and review scores.
  - Supports automated login with user credentials and directs users to room selection and checkout.
- **Syntax**: `"book a hotel in Paris"`, `"find hotel in Tokyo on booking.com"`, `"login to booking.com with username user@test.com and password pass123 and book a hotel in London"`.

### 3. 🖥️ Cross-Platform Desktop OS Agent (`DesktopAgent`)
- **Window Management**: Enumerate active application windows (`list_open_windows`) and switch focus dynamically (`focus_window <App>`).
- **Hotkey & Keystroke Injection**: Programmatically dispatch system shortcuts (e.g., `command+s`, `ctrl+c`, `enter`) and insert keystrokes.
- **File & Download Organization**: Categorize files into organized directory structures (`organize_downloads`).

### 4. 🚀 Compound Application Activity Execution Engine
- **Natural Language Multi-Step Actions**:
  - `"open antigravity and start a new project"` -> Scaffolds a new project directory and launches Antigravity IDE.
  - `"open spotify and play blinding lights"` / `"play starboy on spotify"` -> Dispatches search & playback directly on Spotify.
  - `"open youtube and search for quantum computing"` -> Launches YouTube search with query parameters.
  - `"open maps and navigate to central park"` -> Starts turn-by-turn navigation in Maps.
- **Mobile Android Intent Parity**: Dispatches native Android Intents (`Intent.ACTION_VIEW` with `FLAG_ACTIVITY_NEW_TASK`) on mobile devices via Chaquopy.

---

## 🚀 Getting Started

### 1. Python Backend Setup (Desktop & Server)
The backend serves as the core intelligence and automation layer.

```bash
cd python_backend

# 1. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 2. Install dependencies (FastAPI, Silero ONNX, Piper TTS, Playwright, etc.)
pip install -r requirements.txt
playwright install chromium

# 3. Environment Variables
cp .env.example .env
# Edit .env and configure your OPENAI_API_KEY, GEMINI_API_KEY, etc.

# 4. Run the full-duplex server
python main.py
```
The server runs at `http://localhost:8000` with WebSocket endpoint `ws://localhost:8000/ws`.

### 2. Electron App Setup (Desktop)
The premium desktop orb, 3D avatar, and chat interface.

```bash
cd electron_app

# 1. Install Node dependencies
npm install

# 2. Start the application
npm start
```

### 3. Flutter App Setup (Mobile)
Cross-platform mobile application with 3D VRM rendering, floating system overlay, and native Chaquopy backend.

```bash
cd flutter_mobile

# 1. Get dependencies
flutter pub get

# 2. Run the app on Android device / emulator
flutter run
```

---

## 🧪 Benchmark & Verification Suite

Run automated unit and latency benchmarks:

```bash
cd python_backend
source venv/bin/activate

# 1. Run Sub-300ms Voice Pipeline Benchmark (Silero VAD + Piper TTS)
python tests/test_vad_bargein_pipeline.py

# 2. Run Browser & Desktop Automation Test Suite
python tests/test_browser_desktop_agent.py
```

### Benchmark Results
| Metric | Component | Observed Latency | Target SLA |
|---|---|---|---|
| **VAD Frame Latency** | Silero VAD (ONNX) | **0.24 ms** | < 10 ms |
| **Speech Interruption** | WebSocket `barge_in` | **< 20 ms** | < 50 ms |
| **Time-To-First-Audio (TTFA)**| Piper TTS (ONNX) | **141.6 ms** | < 200 ms |
| **Total Voice Loop** | Full-Duplex Gateway | **~250 ms** | < 300 ms |

---

## 🛠 Complete Feature Set
- **3D VRM Avatar Engine:** Hardware-accelerated WebGL Three.js + `@pixiv/three-vrm` character engine with natural breathing, touch gaze tracking, auto-blinking, facial expressions, and real-time speech lip-sync across Desktop and Mobile.
- **Floating System Overlay:** Android floating assistant head accessible over any application for quick voice queries.
- **Voice Intelligence:** Silero VAD, Piper ONNX streaming TTS, ElevenLabs voice cloning, and Vosk/Whisper STT.
- **Autonomous Browser Automation:** Headless/Headful Playwright agent with form fill, search, and Booking.com workflows.
- **Desktop System Agent:** Multi-platform window focusing, hotkey injection, and directory organization.
- **Multimodal Vision:** Real-time webcam and mobile camera analysis using local Ollama (LLaVA / Llama 3.2 Vision) or cloud providers (GPT-4o / Gemini 1.5 Flash / Claude 3.5 Sonnet).
- **Deep Research Engine:** Parallelized web crawler and synthesis engine via Trafilatura and DuckDuckGo.
- **IoT & Smart Home:** Plug-and-play Connector Gallery (Philips Hue, Tuya, Tasmota, WLED) with mDNS discovery.
- **Memory & Semantic RAG:** SQLite-backed memory for conversation history and personal facts (with semantic retrieval via `all-MiniLM-L6-v2`).
