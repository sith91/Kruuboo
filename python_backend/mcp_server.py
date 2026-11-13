"""Kruboo MCP connector.

Lets any MCP host (Claude Desktop, Claude Code, Cursor, ChatGPT, ...) use Kruboo
as its face: the AI in that host becomes the brain, and Kruboo's avatar speaks,
shows expressions and gestures on the desktop orb and the mobile VRM avatar.

Requires the Kruboo backend (python_backend/main.py) to be running. The backend
writes its port to ~/.kruboo/backend.json on startup; set KRUBOO_URL to override.

Run:
    pip install "mcp>=2"
    python mcp_server.py                      # stdio (Claude Desktop, Claude Code)
    python mcp_server.py --http --port 8765   # Streamable HTTP on 127.0.0.1
"""

import argparse
import asyncio
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

Gesture = Literal["wave", "nod", "heart", "thinking"]
Expression = Literal["happy", "sad", "angry", "surprised", "relaxed", "neutral"]
State = Literal["idle", "listening", "thinking", "speaking"]

DISCOVERY_FILE = Path.home() / ".kruboo" / "backend.json"

mcp = MCPServer(
    name="kruboo",
    title="Kruboo",
    version="0.1.0",
    instructions=(
        "Kruboo is the user's on-screen AI companion: a 3D avatar on their desktop and phone. "
        "Use these tools to give yourself a face and a voice. Call `speak` to say short, "
        "conversational things out loud (one to three sentences; no markdown, links or code). "
        "Pair moments with an `expression` or `gesture` where it feels natural, e.g. wave when "
        "greeting, nod when agreeing, thinking while working on something long. Keep long or "
        "detailed answers in the chat, and speak a brief summary instead."
    ),
)


def backend_url() -> str:
    """Find the running Kruboo backend: KRUBOO_URL, then the discovery file, then port 8000."""
    if os.getenv("KRUBOO_URL"):
        return os.environ["KRUBOO_URL"].rstrip("/")
    try:
        port = int(json.loads(DISCOVERY_FILE.read_text())["port"])
        return f"http://127.0.0.1:{port}"
    except (OSError, ValueError, KeyError, TypeError):
        return "http://127.0.0.1:8000"


class KrubooUnavailable(RuntimeError):
    pass


def _request(method: str, path: str, body: dict | None = None) -> dict:
    url = f"{backend_url()}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    token = os.getenv("KRUBOO_SYNC_TOKEN")
    if token:
        req.add_header("X-Sync-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:300]
        raise KrubooUnavailable(f"Kruboo backend returned HTTP {e.code} for {path}: {detail}") from e
    except (urllib.error.URLError, OSError) as e:
        raise KrubooUnavailable(
            f"Can't reach the Kruboo backend at {backend_url()} ({e}). "
            "Make sure the Kruboo app is running, or set KRUBOO_URL."
        ) from e


async def call(method: str, path: str, body: dict | None = None) -> dict:
    return await asyncio.to_thread(_request, method, path, body)


async def send_event(**event) -> str:
    payload = {k: v for k, v in event.items() if v is not None}
    payload["source"] = "mcp"
    result = await call("POST", "/embodiment/event", payload)
    clients = result.get("delivered_to", 0)
    if clients == 0:
        return "Sent, but no Kruboo avatar is open right now, so nobody saw it."
    return f"Done (shown on {clients} Kruboo screen{'s' if clients != 1 else ''})."


AVATAR = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)


@mcp.tool(annotations=AVATAR)
async def speak(text: str, expression: Expression | None = None, gesture: Gesture | None = None) -> str:
    """Say something out loud through Kruboo's avatar, with lip-sync.

    Keep it short and conversational (spoken, not read): one to three sentences, no
    markdown, URLs or code. Optionally show an expression and/or play a gesture at
    the same time.
    """
    text = text.strip()
    if not text:
        return "Nothing to say: text was empty."
    return await send_event(speak=text[:4000], expression=expression, gesture=gesture)


@mcp.tool(annotations=AVATAR)
async def express(expression: Expression, seconds: float = 3.0) -> str:
    """Show an emotion on the avatar's face for a few seconds (0.2 to 30)."""
    return await send_event(expression=expression, duration=min(max(seconds, 0.2), 30.0))


@mcp.tool(annotations=AVATAR)
async def gesture(name: Gesture, seconds: float = 2.5) -> str:
    """Play a body gesture: wave (greeting), nod (agreeing), heart (gratitude), thinking (working on it)."""
    return await send_event(gesture=name, duration=min(max(seconds, 0.2), 30.0))


@mcp.tool(annotations=AVATAR)
async def set_state(state: State) -> str:
    """Set the avatar's activity state, e.g. 'thinking' before a long task and 'idle' when done."""
    return await send_event(state=state)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
async def status() -> str:
    """Check whether Kruboo is running and which expressions, gestures and states it supports."""
    caps = await call("GET", "/embodiment/capabilities")
    return json.dumps({"backend": backend_url(), **caps})


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
async def remember(fact: str, category: str = "general") -> str:
    """Save a lasting fact about the user to Kruboo's long-term memory (shared with Kruboo's own brain)."""
    await call("POST", "/memory/facts", {"fact": fact.strip(), "category": category})
    return "Saved to Kruboo's memory."


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
async def recall() -> str:
    """List the facts Kruboo remembers about the user."""
    return json.dumps(await call("GET", "/memory/facts"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Kruboo MCP connector")
    parser.add_argument("--http", action="store_true", help="Serve Streamable HTTP instead of stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.http:
        mcp.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
