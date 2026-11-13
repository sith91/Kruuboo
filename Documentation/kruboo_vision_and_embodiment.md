# 🌐 Kruboo: The Face & Embodiment Layer for Modern LLMs

## 🎯 The Core Vision

> **"Modern LLM research is solving the brain. Kruboo solves the face, the senses, and the hands."**

State-of-the-art Large Language Models (Gemini, Claude, GPT, Llama, Gemma, LiteRT) possess immense reasoning and generation capabilities, but they are fundamentally trapped behind generic text boxes, chat histories, or isolated cloud silos. 

**Kruboo** is engineered to be the universal **Embodiment and Action Layer** for any AI model—giving pure neural reasoning an expressive physical presence (3D VRM / Floating HUD), real-time multimodal sensory awareness (sub-300ms voice, full-duplex barge-in, screen & camera vision), and cross-platform OS/web execution powers.

---

## 🏛️ High-Level System Architecture

```
                     ┌─────────────────────────────────────────────────────────┐
                     │              PLUGGABLE AI BRAIN BACKEND                 │
                     │  (Gemini, Claude, OpenAI, Local Ollama, GGUF, LiteRT)   │
                     └────────────────────────────┬────────────────────────────┘
                                                  │ (Full-Duplex WebSockets / IPC)
┌─────────────────────────────────────────────────▼─────────────────────────────────────────────────┐
│                                   KRUBOO EMBODIMENT LAYER                                         │
├────────────────────────────────┬──────────────────────────────────┬───────────────────────────────┤
│         👁️ SENSES              │          🎭 EMBODIMENT           │           🦾 HANDS            │
│  • Silero VAD (0.24ms frame)   │  • 3D VRM Avatar & Bone Rigging  │  • Active Window Focus Mgmt   │
│  • Edge Streaming STT          │  • Real-time Lip-Sync Tracking   │  • OS Hotkey & Shortcut Inject│
│  • Desktop Screen Capture      │  • Dynamic Glassmorphic Siri Orb │  • Playwright Browser Agent   │
│  • Mobile Live Camera Stream   │  • Android Floating System Head  │  • Native Android App Intents │
└────────────────────────────────┴──────────────────────────────────┴───────────────────────────────┘
```

---

## 🌟 The Three Pillars of Kruboo

### 1. 👁️ Multimodal Sensory Perception (The Ears & Eyes)
* **Sub-300ms Conversational Loop:** Employs Silero VAD for microsecond voice activity detection paired with streaming speech recognition.
* **Instant Barge-In (Full-Duplex):** Users can naturally interrupt the assistant mid-sentence. Audio streaming instantly halts on client and server when new speech is detected.
* **Spatial & Screen Vision:** Real-time visual context feeds screen frames on desktop and camera streams on mobile directly into vision-enabled models.

### 2. 🎭 Expressive Embodiment (The Face & Voice)
* **3D VRM & Lip-Sync:** Bridges text/phoneme streams to real-time blendshape morph targets for lifelike facial expressions, blinking, and speech animation.
* **Dual Form Factor UI:**
  * **Electron Desktop:** Transparent glassmorphic interface with interactive 3D avatar and Siri Orb animations.
  * **Flutter Mobile:** Non-intrusive floating system overlay that hovers over other native applications.
* **Mixed Reality Ready:** Architecture designed for spatial computing and MR headset overlays.

### 3. 🦾 Universal Execution & Autonomy (The Hands)
* **Desktop Agent:** Controls window focus, hotkeys, file management, and application switching.
* **Autonomous Web Driving:** Playwright-powered browser automation for deep web research, form submissions, and automated reservations (e.g. Booking.com).
* **Native Mobile Intents:** Interacts seamlessly with system applications (Spotify, Maps, Contacts, Dialers) via Android Intents through Chaquopy foreground services.

---

## ⚖️ Kruboo vs. Closed Assistant Ecosystems (e.g., Meta/Facebook Muse)

| Key Vector | Proprietary Closed Assistants (e.g., Muse / Meta AI) | Kruboo AI Assistant |
| :--- | :--- | :--- |
| **Model Independence** | Locked into proprietary cloud provider models | **Any LLM Brain**: Switch instantly between Cloud (Gemini/Claude) and Local (LiteRT/Ollama) |
| **OS-Level Control** | Sandboxed in chat apps or smart glasses | **Full OS Autonomy**: Active window focus, hotkey injection, file organization |
| **Web Automation** | Read-only search retrieval | **Live Action**: Autonomous multi-step Playwright browser navigation |
| **Mobile Integration** | Confined within messaging UI | **System-Wide Overlay**: Transparent floating widget with native Android Intents |
| **Voice Latency** | Cloud round-trips (~600ms - 1500ms) | **Sub-300ms Pipeline**: Local Silero VAD + ONNX streaming TTS with instant barge-in |
| **Visual Avatar** | 2D chat bubbles or audio-only | **Interactive 3D VRM**: Full phoneme lip-sync and dynamic expressions |
| **Data Privacy** | Cloud ingestion by platform vendor | **Self-Sovereign**: Local SQLite memory, optional 100% offline execution |

---

## 🗺️ Strategic Roadmap

1. **Pluggable Intelligence**: Seamless zero-config swapping between frontier cloud APIs and locally accelerated on-device runtimes (LiteRT / ONNX).
2. **Universal Cross-App Memory**: Unified episodic vector memory linking desktop activity, mobile interactions, and web sessions.
3. **Spatial Embodiment**: Expanding the 3D VRM avatar into spatial computing environments for MR headset HUDs.
