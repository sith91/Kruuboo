# Kruboo AI Assistant

An ultra-low-latency, cross-platform AI assistant ecosystem engineered for real-time sub-300ms voice interaction, multi-modal vision, autonomous browser automation (Playwright), cross-platform desktop control, and mobile integration.

## 🚀 Quick Navigation
- 🌟 **[Kruboo Vision: The Face & Embodiment Layer for Modern LLMs](./Documentation/kruboo_vision_and_embodiment.md)**: Product vision, embodiment architecture, and ecosystem comparison.
- 📦 **[Desktop Installers](./Documentation/desktop_installers.md)**: Build and install Kruboo on macOS, Windows and Linux.
- 🤖 **[Use Kruboo with Claude](./Documentation/connect_to_claude.md)**: One-click setup guide for everyone: Claude talks, smiles and waves through Kruboo.
- 🔌 **[MCP Connector: Give Any AI a Face](./Documentation/mcp_connector.md)**: Let Claude Desktop, Claude Code, Cursor, ChatGPT and other MCP apps drive Kruboo's avatar.
- 📖 **[Main Documentation & Setup](./Documentation/README.md)**: Full architecture, getting started instructions, and feature details.
- ⚡ **[Dynamic App Discovery & Universal UI Automation](./Documentation/dynamic_app_discovery_and_automation.md)**: OS-level application indexing, category-based GUI automation, and web search fallback.
- 📱 **[Flutter Mobile Guide](./Documentation/flutter_app_README.md)**: 3D VRM rendering, floating system overlay, and native Android Intent execution.
- 📦 **[Android APK Build Guide](./Documentation/BUILD_APK.md)**: Chaquopy foreground service and APK compilation steps.
- 📋 **[Architecture & Development Plan](./Documentation/ai_assistant_plan.md)**: Complete multi-phase architecture.
- 🥽 **[Mixed Reality Roadmap](./Documentation/MR_HEADSET_ROADMAP.md)**: Spatial computing & MR headset integration.

---

## ⚡ Key Highlights
1. **Sub-300ms Voice Pipeline**: Silero VAD (0.24ms frame inference) + Piper ONNX streaming TTS with instant voice interruption (barge-in) over full-duplex WebSockets.
2. **Autonomous Browser Automation**: Playwright-powered web automation supporting form-filling, deep research, and automated Booking.com hotel reservations.
3. **Desktop OS Agent**: Cross-platform active window management, focus switching, system hotkey injection, and folder organization.
4. **Compound Application Activities**: Natural language triggers for complex multi-step tasks (e.g. `"open antigravity and start a new project"`, `"open spotify and play blinding lights"`), supported across Desktop and Mobile via Android Intents.
5. **Dual Frontend Ecosystem**:
   - **Electron Desktop**: Glassmorphic UI with Siri Orb and 3D VRM Avatar.
   - **Flutter Mobile**: Transparent floating assistant head with real-time lip-sync and camera vision.
