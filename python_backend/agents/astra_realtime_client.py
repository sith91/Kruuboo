import os
import sys
import json
import asyncio
import base64
import urllib.parse
from typing import Dict, Any, Optional, Callable, List
import websockets

from tools.system_tools import (
    open_application, close_application, conduct_app_activity,
    take_note, get_time, get_weather, get_system_stats,
    control_media, messaging_tool, make_call, set_alarm
)
from tools.spatial_grounding import SpatialGroundingEngine
from tools.app_discovery import AppDiscoveryEngine
from plugins.desktop_agent import DesktopAgent
from plugins.browser_agent import BrowserAgent

class AstraRealtimeClient:
    """
    Astra / Realtime Multimodal Voice & Tool Execution Client.
    Connects to OpenAI Realtime API (or Gemini Multimodal Live API), registers Kruboo's
    complete UI automation catalog as tools, handles bidirectional audio/vision streaming,
    and dispatches autonomous tool actions.
    """

    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4o-realtime-preview", voice: str = "alloy"):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.model = model
        self.voice = voice
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self.is_connected = False
        self._desktop_agent = DesktopAgent()
        self._browser_agent = BrowserAgent(headless=True)
        self.active_session_config: Dict[str, Any] = {}

    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        """Generates the JSON Schema tool definitions for Astra's real-time session."""
        installed_apps = AppDiscoveryEngine.get_app_names()[:50]
        
        return [
            {
                "type": "function",
                "name": "conduct_app_activity",
                "description": "Opens any installed application on the computer and performs an activity. If the application is not installed, automatically searches the web on the default browser.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "app_name": {
                            "type": "string",
                            "description": f"Name of the application. Discovered installed apps include: {', '.join(installed_apps[:20])}"
                        },
                        "action": {
                            "type": "string",
                            "description": "Action type, e.g. search, play, open, create, write, navigate"
                        },
                        "details": {
                            "type": "string",
                            "description": "Details of the activity, e.g. query, song title, project name, recipient"
                        }
                    },
                    "required": ["app_name", "action", "details"]
                }
            },
            {
                "type": "function",
                "name": "send_message",
                "description": "Automates messaging across WhatsApp, Apple Messages (iMessage), Telegram, Slack, and Viber by searching contacts and auto-sending messages.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "platform": {
                            "type": "string",
                            "enum": ["whatsapp", "imessage", "telegram", "slack", "viber", "email"],
                            "description": "Target messaging platform"
                        },
                        "recipient": {
                            "type": "string",
                            "description": "Contact name or phone number"
                        },
                        "message": {
                            "type": "string",
                            "description": "Message content to send"
                        }
                    },
                    "required": ["platform", "recipient", "message"]
                }
            },
            {
                "type": "function",
                "name": "spatial_click",
                "description": "Clicks at normalized screen coordinates (0 to 1000) identified visually on the screen.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "norm_x": { "type": "number", "description": "Horizontal normalized coordinate (0 to 1000)" },
                        "norm_y": { "type": "number", "description": "Vertical normalized coordinate (0 to 1000)" },
                        "button": { "type": "string", "enum": ["left", "right"], "default": "left" }
                    },
                    "required": ["norm_x", "norm_y"]
                }
            },
            {
                "type": "function",
                "name": "spatial_type",
                "description": "Clicks at normalized coordinates and types text into the focused input field.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "norm_x": { "type": "number", "description": "Horizontal normalized coordinate (0 to 1000)" },
                        "norm_y": { "type": "number", "description": "Vertical normalized coordinate (0 to 1000)" },
                        "text": { "type": "string", "description": "Text to type into the focused element" }
                    },
                    "required": ["norm_x", "norm_y", "text"]
                }
            },
            {
                "type": "function",
                "name": "desktop_os_action",
                "description": "Performs desktop OS window management, hotkey dispatch, or directory organization.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["list_open_windows", "focus_window", "send_hotkey", "type_into_window", "organize_directory"]
                        },
                        "window_name": { "type": "string", "description": "App or window title for focus_window" },
                        "keys": { "type": "array", "items": { "type": "string" }, "description": "Keys list for send_hotkey, e.g. ['command', 's']" },
                        "text": { "type": "string", "description": "Text to type for type_into_window" }
                    },
                    "required": ["action"]
                }
            },
            {
                "type": "function",
                "name": "browser_automation",
                "description": "Autonomous Playwright browser automation for complex multi-step web scraping and hotel reservations.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": { "type": "string", "enum": ["navigate", "click", "fill", "book_hotel", "close"] },
                        "destination": { "type": "string", "description": "Destination for hotel booking" },
                        "url": { "type": "string", "description": "URL to navigate to" }
                    },
                    "required": ["action"]
                }
            },
            {
                "type": "function",
                "name": "control_media",
                "description": "Controls music playback on Spotify or Apple Music.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command": { "type": "string", "enum": ["play", "pause", "stop", "next", "previous"] },
                        "query": { "type": "string", "description": "Song/artist query to play" }
                    },
                    "required": ["command"]
                }
            },
            {
                "type": "function",
                "name": "system_info_and_notes",
                "description": "Queries device system status, weather, time, or takes persistent notes.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "tool": { "type": "string", "enum": ["get_time", "get_weather", "get_system_stats", "take_note"] },
                        "location": { "type": "string", "description": "Location for weather" },
                        "note": { "type": "string", "description": "Content for take_note" }
                    },
                    "required": ["tool"]
                }
            }
        ]

    async def execute_tool(self, name: str, args: Dict[str, Any]) -> str:
        """Asynchronously dispatches tool calls from Astra to Kruboo's native execution engines."""
        try:
            if name == "conduct_app_activity":
                return conduct_app_activity(args.get("app_name", ""), args.get("action", ""), args.get("details", ""))

            elif name == "send_message":
                return messaging_tool(args.get("platform", "whatsapp"), args.get("recipient", ""), args.get("message", ""))

            elif name == "spatial_click":
                return SpatialGroundingEngine.click_at(args.get("norm_x", 0), args.get("norm_y", 0), args.get("button", "left"))

            elif name == "spatial_type":
                return SpatialGroundingEngine.type_at(args.get("norm_x", 0), args.get("norm_y", 0), args.get("text", ""))

            elif name == "desktop_os_action":
                action = args.get("action", "")
                if action == "list_open_windows":
                    return self._desktop_agent.list_open_windows()
                elif action == "focus_window":
                    return self._desktop_agent.focus_window(args.get("window_name", ""))
                elif action == "send_hotkey":
                    return self._desktop_agent.send_hotkey(args.get("keys", []))
                elif action == "type_into_window":
                    return self._desktop_agent.type_into_window(args.get("text", ""))
                elif action == "organize_directory":
                    return self._desktop_agent.organize_directory()
                return f"Unknown desktop action: {action}"

            elif name == "browser_automation":
                act = args.get("action", "")
                if act == "book_hotel":
                    return self._browser_agent.execute("book_hotel", {"destination": args.get("destination", "")})
                elif act == "navigate":
                    return self._browser_agent.execute("navigate", {"url": args.get("url", "")})
                elif act == "close":
                    return self._browser_agent.execute("close", {})
                return f"Unknown browser action: {act}"

            elif name == "control_media":
                return control_media(args.get("command", "play"), args.get("query", ""))

            elif name == "system_info_and_notes":
                tool = args.get("tool", "")
                if tool == "get_time": return get_time()
                elif tool == "get_weather": return get_weather(args.get("location", "current location"))
                elif tool == "get_system_stats": return get_system_stats()
                elif tool == "take_note": return take_note(args.get("note", ""))
                return f"Unknown tool: {tool}"

            else:
                return f"Tool '{name}' is not recognized."
        except Exception as e:
            return f"Error executing tool '{name}': {str(e)}"

    async def connect(self, ws_url: Optional[str] = None):
        """Establishes bidirectional WebSocket stream with Astra / Realtime API."""
        if not self.api_key:
            print("[AstraClient] No API key configured. Operating in simulation/local mode.")
            self.is_connected = False
            return

        target_url = ws_url or f"wss://api.openai.com/v1/realtime?model={self.model}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "OpenAI-Beta": "realtime=v1"
        }

        try:
            self.ws = await websockets.connect(target_url, extra_headers=headers)
            self.is_connected = True
            print(f"[AstraClient] Connected to Astra Realtime API ({self.model})")
            
            # Send session initialization with Kruboo tool catalog
            session_update = {
                "type": "session.update",
                "session": {
                    "modalities": ["text", "audio"],
                    "instructions": (
                        "You are Kruboo, an ultra-intelligent, friendly, and highly proactive 3D avatar voice assistant. "
                        "You have full control of the computer via native tools. "
                        "Keep all voice responses natural, concise, and direct. "
                        "When the user requests opening apps, playing music, sending messages, or screen actions, call your native tools immediately."
                    ),
                    "voice": self.voice,
                    "input_audio_format": "pcm16",
                    "output_audio_format": "pcm16",
                    "input_audio_transcription": { "model": "whisper-1" },
                    "turn_detection": {
                        "type": "server_vad",
                        "threshold": 0.5,
                        "prefix_padding_ms": 300,
                        "silence_duration_ms": 200
                    },
                    "tools": self.get_tool_definitions(),
                    "tool_choice": "auto"
                }
            }
            await self.ws.send(json.dumps(session_update))

        except Exception as e:
            print(f"[AstraClient] Connection error: {e}")
            self.is_connected = False

    async def send_audio_chunk(self, pcm16_bytes: bytes):
        """Sends raw PCM16 audio chunks to Astra."""
        if not self.is_connected or not self.ws:
            return
        b64_audio = base64.b64encode(pcm16_bytes).decode("utf-8")
        event = {
            "type": "input_audio_buffer.append",
            "audio": b64_audio
        }
        await self.ws.send(json.dumps(event))

    async def send_image_frame(self, jpeg_bytes: bytes):
        """Sends a JPEG camera or screen capture frame to Astra for visual grounding."""
        if not self.is_connected or not self.ws:
            return
        b64_img = base64.b64encode(jpeg_bytes).decode("utf-8")
        event = {
            "type": "conversation.item.create",
            "item": {
                "type": "message",
                "role": "user",
                "content": [
                    {
                        "type": "input_image",
                        "image": b64_img
                    }
                ]
            }
        }
        await self.ws.send(json.dumps(event))

    async def listen_loop(self, on_audio_delta: Optional[Callable[[bytes, str], Any]] = None, on_transcript: Optional[Callable[[str, str], Any]] = None):
        """Main listening loop receiving events, executing tools, and streaming viseme/audio deltas."""
        if not self.ws:
            return

        try:
            async for message in self.ws:
                event = json.loads(message)
                e_type = event.get("type", "")

                # 1. Output audio stream delta
                if e_type == "response.audio.delta":
                    delta_b64 = event.get("delta", "")
                    if delta_b64 and on_audio_delta:
                        audio_bytes = base64.b64decode(delta_b64)
                        # Pass audio delta along with emotion estimate
                        await on_audio_delta(audio_bytes, "neutral")

                # 2. Text/Transcript delta
                elif e_type == "response.audio_transcript.delta":
                    transcript = event.get("delta", "")
                    if transcript and on_transcript:
                        await on_transcript(transcript, "assistant")

                # 3. Autonomous Tool / Function Call Trigger
                elif e_type == "response.function_call_arguments.done":
                    call_id = event.get("call_id")
                    tool_name = event.get("name")
                    raw_args = event.get("arguments", "{}")
                    try:
                        args = json.loads(raw_args)
                    except Exception:
                        args = {}

                    print(f"[AstraClient] Executing tool: {tool_name} with args: {args}")
                    tool_output = await self.execute_tool(tool_name, args)
                    print(f"[AstraClient] Tool output: {tool_output}")

                    # Return tool output to Astra session
                    tool_response_event = {
                        "type": "conversation.item.create",
                        "item": {
                            "type": "function_call_output",
                            "call_id": call_id,
                            "output": str(tool_output)
                        }
                    }
                    await self.ws.send(json.dumps(tool_response_event))

                    # Trigger response creation to have Astra synthesize spoken confirmation
                    await self.ws.send(json.dumps({"type": "response.create"}))

        except Exception as e:
            print(f"[AstraClient] Listen loop encountered: {e}")
            self.is_connected = False
