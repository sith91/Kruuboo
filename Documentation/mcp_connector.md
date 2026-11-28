# 🔌 Kruboo MCP Connector: Give Any AI a Face

Kruboo normally uses its own brain: you pick a model in Settings and Kruboo talks to it.
The **MCP connector** turns this around. Any app that supports the
[Model Context Protocol](https://modelcontextprotocol.io) (Claude Desktop, Claude Code,
Cursor, ChatGPT and others) can use Kruboo as **its** face. The AI in that app becomes the
brain, and Kruboo's avatar speaks, reacts and gestures on your desktop and phone.

```
Claude Desktop / Claude Code / Cursor / ChatGPT …
        │  MCP (stdio or Streamable HTTP)
        ▼
python_backend/mcp_server.py
        │  HTTP: POST /embodiment/event
        ▼
python_backend/main.py ── WebSocket {"type": "embodiment"} ──► Desktop orb (orb.html)
                                                            └─► Mobile VRM avatar (Flutter)
```

## Tools the AI gets

| Tool | What it does |
|---|---|
| `speak(text, expression?, gesture?)` | Says something out loud with lip-sync, optionally with an expression and gesture |
| `express(expression, seconds)` | Shows an emotion: `happy`, `sad`, `angry`, `surprised`, `relaxed`, `neutral` |
| `gesture(name, seconds)` | Plays a gesture: `wave`, `nod`, `heart`, `thinking` |
| `set_state(state)` | Sets the activity state: `idle`, `listening`, `thinking`, `speaking` |
| `status()` | Checks that Kruboo is running and how many avatars are open |
| `remember(fact)` / `recall()` | Reads and writes Kruboo's long-term memory, shared with Kruboo's own brain |

## Setup with the installed app

**Easiest:** in Kruboo, open **Settings → Plugins → Use Kruboo with Claude** and click
**Connect**. That adds the connector to Claude Desktop for you (see
[Use Kruboo with Claude](./connect_to_claude.md)). To set it up by hand instead:

The installers ship the connector as a ready-made program, so you don't need Python. Point your
AI app at it:

| OS | Connector path |
|---|---|
| macOS | `/Applications/Kruboo.app/Contents/Resources/kruboo_mcp/kruboo_mcp` |
| Windows | `%LOCALAPPDATA%\Programs\Kruboo\resources\kruboo_mcp\kruboo_mcp.exe` |
| Linux (.deb/.rpm) | `/opt/Kruboo/resources/kruboo_mcp/kruboo_mcp` |

For example, in Claude Desktop's `claude_desktop_config.json` on macOS:

```json
{
  "mcpServers": {
    "kruboo": {
      "command": "/Applications/Kruboo.app/Contents/Resources/kruboo_mcp/kruboo_mcp"
    }
  }
}
```

On Windows, write the path with doubled backslashes and your real user folder, e.g.
`"C:\\Users\\you\\AppData\\Local\\Programs\\Kruboo\\resources\\kruboo_mcp\\kruboo_mcp.exe"`.
Keep Kruboo running while you use the connector.

## Setup from source

1. Start Kruboo as usual. On startup the backend writes its port to `~/.kruboo/backend.json`,
   which is how the connector finds it.
2. Install the MCP SDK (Python 3.10+):
   ```bash
   pip install -r python_backend/requirements_mcp.txt
   ```
3. Add the connector to your AI app.

### Claude Desktop

Edit `claude_desktop_config.json` (Settings → Developer → Edit Config) and use the absolute path
to your checkout:

```json
{
  "mcpServers": {
    "kruboo": {
      "command": "python",
      "args": ["/path/to/Kruuboo/python_backend/mcp_server.py"]
    }
  }
}
```

Restart Claude Desktop, then try: *"Say hi to me through Kruboo and wave."*

### Claude Code

```bash
claude mcp add kruboo -- python /path/to/Kruuboo/python_backend/mcp_server.py
```

### Apps that connect over HTTP

```bash
python python_backend/mcp_server.py --http --port 8765
```

The MCP endpoint is then `http://127.0.0.1:8765/mcp`. It listens on localhost only. To offer it
as a remote connector (for example in claude.ai), put it behind HTTPS with authentication. Don't
expose it directly to the internet.

## Configuration

| Variable | Purpose |
|---|---|
| `KRUBOO_URL` | Backend URL, e.g. `http://127.0.0.1:8001`. Overrides `~/.kruboo/backend.json` |
| `KRUBOO_SYNC_TOKEN` | Paired-device token, needed only when the backend runs on another machine |

## Embodiment HTTP API

You don't have to use MCP: any program can drive the avatar directly.

```bash
curl -X POST http://127.0.0.1:8000/embodiment/event \
  -H "Content-Type: application/json" \
  -d '{"speak": "Hello!", "expression": "happy", "gesture": "wave", "duration": 3}'
```

| Field | Type | Notes |
|---|---|---|
| `speak` | string | Up to 4000 characters, spoken with the avatar's TTS |
| `expression` | enum | `happy`, `sad`, `angry`, `surprised`, `relaxed`, `neutral` |
| `gesture` | enum | `wave`, `nod`, `heart`, `thinking` |
| `state` | enum | `idle`, `listening`, `thinking`, `speaking` (ignored when `speak` is set) |
| `duration` | number | Seconds the expression or gesture lasts (0.2–30, default 2.5) |

`GET /embodiment/capabilities` lists the supported values and the number of connected avatars.
Both endpoints use the same auth as the rest of the API: open on localhost, and a paired-device
token (`X-Sync-Token`) from other machines.

Every connected client receives `{"type": "embodiment", "payload": {...}}` over the
`/ws/{token}` WebSocket. To add a new face (a web page, a game engine or an MR headset), connect
to that WebSocket and handle the event.
