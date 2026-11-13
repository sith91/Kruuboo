# AI Assistant (Flutter + Electron + Python) Implementation Plan

## Overview
This project involves building a sophisticated AI Assistant with dual frontends (Flutter and Electron) and a single Python backend. The assistant supports voice and text inputs, executes autonomous browser automation (Playwright), manages desktop applications and windows, performs compound mobile application activities via Android Intents, conducts parallelized web research, and interfaces with both cloud-based and local LLMs.

---

## Architecture

### 1. Frontends: Flutter & Electron
The project provides two independent user interfaces:
- **Flutter App:** Ideal for mobile deployment and cross-platform consistency. Features an offline 3D VRM avatar WebGL engine, draggable floating system overlay (`flutter_overlay_window`), multimodal camera analysis, and native Android Intent execution.
- **Electron App:** Ideal for a dedicated desktop experience (macOS, Windows, Linux). Features a native-feeling glassmorphic chat interface, Siri Orb, 3D VRM Avatar, and Web APIs for voice input.
- **Communication:** Frontends connect to the Python backend via bidirectional WebSockets for real-time streaming and sync, with REST APIs used for static configurations.

### 2. Backend: Python
The Python backend acts as the brain of the assistant:
- **Server:** FastAPI for handling WebSocket streaming and REST endpoints.
- **Capabilities:**
  - **Sub-300ms Voice Pipeline:** Silero VAD (0.24ms inference) + Piper ONNX neural TTS (141.6ms TTFA) with instant full-duplex WebSocket barge-in cancellation.
  - **Browser Automation Agent (`BrowserAgent`):** Playwright Chromium engine with text/selector interaction, autonomous form filling, and complete Booking.com hotel search and reservation workflows.
  - **Desktop OS Agent (`DesktopAgent`):** Window enumeration, focus switching, system hotkey injection, and directory organization.
  - **Compound Application Activity Engine:** Natural language multi-step actions (`"open antigravity and start a new project"`, `"open spotify and play blinding lights"`, `"open maps and navigate to central park"`).
  - **Mobile Intent Dispatcher:** Native Android URL & Intent handling via Chaquopy / PyJNIus (`Intent.ACTION_VIEW` with `FLAG_ACTIVITY_NEW_TASK`).
  - **IoT Control:** A modular plugin system for controlling smart home devices (Hue, Tuya, Tasmota, WLED) via a "Connector Gallery" with mDNS auto-discovery.
  - **Memory & Personal RAG:** SQLite-based storage for user facts (`all-MiniLM-L6-v2` semantic search), chat history, and automation rules.
  - **Automation Engine:** Daemon thread evaluating rules (time, battery, email, weather, stock, calendar) to trigger automated actions.
  - **Local P2P Sync:** Cross-device pairing over the local network using Zeroconf discovery and secure base64 QR code payload exchange.
  - **LLM Integration:** OpenAI GPT-4o, Google Gemini 1.5 Flash, Anthropic Claude 3.5 Sonnet, DeepSeek V3/R1, and local offline Ollama / GPT4All models.

---

## Development Phases

### Phase 1: Setup & Basic Communication
- Create Flutter, Electron, and Python project directories.
- Setup FastAPI server with WebSocket and REST endpoints.
- Establish text-based communication between frontends and backend.

### Phase 2: Core Assistant Logic & LLM Setup
- Integrate cloud and local LLMs (Ollama, Gemini, OpenAI, Claude, DeepSeek).
- Dynamic intent routing for system tools vs. general conversational prompts.

### Phase 3: Advanced System Interactions
- "Open App", "Take Notes", and Personal RAG SQLite fact memory.
- Parallelized web research engine via DuckDuckGo and Trafilatura.
- Background rule-based automation engine and local P2P pairing.

### Phase 4: Voice & Multimodal Vision
- 3D VRM avatar WebGL engine with lip-sync and dynamic facial expressions.
- Camera and webcam vision pipeline with Ollama/Cloud models.

### Phase 5: Optimization & Real-Time Performance
- Persistent full-duplex WebSocket streaming.
- Thread-safe background dispatch for heavy AI and research tasks.
- IoT "Connector Gallery" architecture for non-technical smart home setup.

### Phase 6: Astra-Level Voice & Multi-Modal Automation (Completed)
- **Sub-300ms Voice Pipeline**: Integrated Silero VAD (0.24ms frame latency) and Piper ONNX TTS (141.6ms TTFA) with instant speech interruption (`barge_in`).
- **Autonomous Web Automation**: Built `BrowserAgent` powered by Playwright with Booking.com hotel booking automation.
- **Desktop Control**: Built `DesktopAgent` for window listing, focus switching, hotkey injection, and folder organization.
- **Compound App Execution**: Built natural language multi-step app actions for Desktop and Flutter Mobile (Chaquopy).

---

## Verification & Test Commands

```bash
cd python_backend
source venv/bin/activate

# 1. Run Sub-300ms Voice Benchmark
python tests/test_vad_bargein_pipeline.py

# 2. Run Browser & Desktop Automation Test Suite
python tests/test_browser_desktop_agent.py
```
