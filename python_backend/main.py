# Must run before the imports below: some modules open files (e.g. memory.db)
# relative to the working directory as soon as they are imported.
from tools.app_paths import prepare_data_dir
prepare_data_dir()

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Header, Request, Depends, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Literal, Optional, get_args
from agents.assistant import handle_user_query, stream_user_query, infer_face_embodiment, _gmail_plugin, _calendar_plugin, memory
from tools.object_detector import detect_objects_locally
import uvicorn
import os
import io
import json
import base64
import asyncio
from tools.stt import transcribe_audio_bytes
from tools.sync_manager import LocalSyncManager
from tools.automation_engine import AutomationEngine
from tools.streaming_vad import SileroVADStream
from tools.piper_tts import PiperTTSEngine, SentenceStreamBuffer

import socket

def get_free_port(start_port: int = 8000) -> int:
    port = start_port
    while True:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("0.0.0.0", port))
                return port
            except OSError:
                port += 1

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="AI Assistant API", description="Backend for Desktop AI Assistant")

# Enable CORS for local Electron client access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

requested_port = int(os.getenv("PORT", 8000))
backend_port = get_free_port(requested_port)
sync_manager = LocalSyncManager(port=backend_port)

def _write_backend_discovery(port: int):
    try:
        from pathlib import Path
        discovery_dir = Path.home() / ".kruboo"
        discovery_dir.mkdir(parents=True, exist_ok=True)
        (discovery_dir / "backend.json").write_text(json.dumps({"port": port}))
    except Exception:
        pass

_write_backend_discovery(backend_port)

# Initialize engine with callback to broadcast notifications via WebSocket
def broadcast_notification(data):
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.run_coroutine_threadsafe(manager.broadcast(data), loop)
    except: pass

auto_engine = AutomationEngine(broadcast_callback=broadcast_notification)

LOCK_PATH = "/tmp/kruboo_chat_active.lock"

def lock_training():
    try:
        with open(LOCK_PATH, "w") as f:
            f.write("active")
    except:
        pass

def unlock_training():
    try:
        if os.path.exists(LOCK_PATH):
            os.remove(LOCK_PATH)
    except:
        pass

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        try:
            if websocket in self.active_connections:
                self.active_connections.remove(websocket)
        except ValueError:
            pass

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                pass

manager = ConnectionManager()

LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")

# ── Embodiment API ────────────────────────────────────────────────────────
# Lets an external brain (e.g. an MCP host such as Claude Desktop, via
# mcp_server.py) drive Kruboo's face: speech, expressions, gestures and
# orb state. Events are broadcast to every connected client (desktop orb
# and mobile VRM avatar) as {"type": "embodiment", "payload": {...}}.

EmbodimentGesture = Literal["wave", "nod", "heart", "thinking"]
EmbodimentExpression = Literal["happy", "sad", "angry", "surprised", "relaxed", "neutral"]
EmbodimentState = Literal["idle", "listening", "thinking", "speaking"]

class EmbodimentEvent(BaseModel):
    speak: Optional[str] = Field(default=None, max_length=4000)
    gesture: Optional[EmbodimentGesture] = None
    expression: Optional[EmbodimentExpression] = None
    state: Optional[EmbodimentState] = None
    duration: float = Field(default=2.5, ge=0.2, le=30.0)
    source: str = Field(default="external", max_length=64)

EMBODIMENT_CAPABILITIES = {
    "gestures": list(get_args(EmbodimentGesture)),
    "expressions": list(get_args(EmbodimentExpression)),
    "states": list(get_args(EmbodimentState)),
}

@app.websocket("/ws/{token}")
async def websocket_endpoint(websocket: WebSocket, token: str):
    # Verify token: "localhost" token is ONLY accepted from loopback addresses
    client_host = websocket.client.host if websocket.client else ""
    is_loopback = client_host in LOOPBACK_HOSTS
    if not sync_manager.verify_token(token) and not (token == "localhost" and is_loopback):
        await websocket.close(code=1008)
        return
    
    await manager.connect(websocket)
    vad = SileroVADStream()
    active_chat_task: Optional[asyncio.Task] = None
    piper_tts = PiperTTSEngine.get_instance()

    async def cancel_active_task():
        nonlocal active_chat_task
        if active_chat_task and not active_chat_task.done():
            active_chat_task.cancel()
            try:
                await active_chat_task
            except (asyncio.CancelledError, Exception):
                pass
            active_chat_task = None
            try:
                await websocket.send_json({"type": "interrupt", "reason": "barge_in"})
            except Exception:
                pass

    async def handle_streaming_response(query_data: dict, stream_audio: bool = False):
        query = query_data.get("query")
        if not query:
            return
        
        print(f"WS: Streaming query: {query} (stream_audio={stream_audio})")
        # Broadcast user message first to all devices
        await manager.broadcast({"type": "message", "role": "user", "content": query})
        await manager.broadcast({
            "type": "embodiment",
            "state": "thinking",
            "gesture": "thinking",
            "duration": 3.0,
            "source": "llm",
        })
        
        full_response = ""
        sent_face_embodiment = False
        sentence_buffer = SentenceStreamBuffer()
        lock_training()
        loop = asyncio.get_running_loop()

        def get_voice_error_summary(error_text: str) -> str:
            err_lower = error_text.lower()
            if any(k in err_lower for k in ["503", "high demand", "overloaded", "service busy", "unavailable"]):
                return "The AI servers are currently busy. Please try again in a moment, or switch to a local model in Settings."
            if any(k in err_lower for k in ["404", "not found"]):
                return "The selected model is unavailable. Please choose another model in Settings."
            if any(k in err_lower for k in ["429", "rate limit"]):
                return "The rate limit was reached. Please wait a moment or switch models in Settings."
            if any(k in err_lower for k in ["402", "balance", "billing"]):
                return "Your API account balance is exhausted. Please check Settings."
            if any(k in err_lower for k in ["401", "403", "api key", "authentication"]):
                return "Please check your API key in Settings."
            if any(k in err_lower for k in ["offline", "connection refused"]):
                return "Could not connect to the local model server."
            return "Sorry, I encountered an issue connecting to the AI service."

        is_error_response = False
        feeling = query_data.get("feeling", "professional")
        try:
            async for chunk in stream_user_query(
                query=query,
                language=query_data.get("language", "en-US"),
                assistant_name=query_data.get("assistant_name", "Assistant"),
                provider=query_data.get("llm_provider", "local"),
                model=query_data.get("llm_model", "llama-3"),
                api_key=query_data.get("api_key", ""),
                allow_web_search=query_data.get("allow_web_search", True),
                feeling=feeling,
                chat_id=query_data.get("chat_id", "default"),
                image=query_data.get("image", None),
                privacy_mode=query_data.get("privacy_mode", False),
                custom_base_url=query_data.get("custom_base_url", "")
            ):
                try:
                    chunk_str = chunk.decode() if isinstance(chunk, bytes) else chunk
                    chunk_data = json.loads(chunk_str.strip())
                    token = chunk_data.get('token', '')
                    action = chunk_data.get('action', '')
                    emb = chunk_data.get('embodiment')

                    if emb and not sent_face_embodiment:
                        sent_face_embodiment = True
                        await manager.broadcast({
                            "type": "embodiment",
                            "expression": emb.get("expression"),
                            "gesture": emb.get("gesture"),
                            "state": "speaking",
                            "duration": 4.0,
                            "source": "llm",
                        })

                    if token:
                        full_response += token
                        await websocket.send_json({"type": "chat_token", "payload": chunk_data})

                        if action == "error" or "⚠️" in token:
                            is_error_response = True
                            if stream_audio and piper_tts.is_available:
                                voice_error = get_voice_error_summary(token)
                                wav_bytes = await loop.run_in_executor(None, piper_tts.synthesize_wav, voice_error)
                                if wav_bytes:
                                    b64_audio = base64.b64encode(wav_bytes).decode('utf-8')
                                    await websocket.send_json({
                                        "type": "audio_chunk",
                                        "payload": {
                                            "text": voice_error,
                                            "audio_base64": b64_audio,
                                            "format": "wav",
                                            "sample_rate": piper_tts.sample_rate
                                        }
                                    })
                        elif not is_error_response and stream_audio and piper_tts.is_available:
                            ready_clauses = sentence_buffer.add_token(token)
                            for clause in ready_clauses:
                                wav_bytes = await loop.run_in_executor(None, piper_tts.synthesize_wav, clause)
                                if wav_bytes:
                                    b64_audio = base64.b64encode(wav_bytes).decode('utf-8')
                                    await websocket.send_json({
                                        "type": "audio_chunk",
                                        "payload": {
                                            "text": clause,
                                            "audio_base64": b64_audio,
                                            "format": "wav",
                                            "sample_rate": piper_tts.sample_rate
                                        }
                                    })
                except asyncio.CancelledError:
                    raise
                except Exception as ex:
                    pass

            if not is_error_response and stream_audio and piper_tts.is_available:
                remaining_clause = sentence_buffer.flush()
                if remaining_clause:
                    wav_bytes = await loop.run_in_executor(None, piper_tts.synthesize_wav, remaining_clause)
                    if wav_bytes:
                        b64_audio = base64.b64encode(wav_bytes).decode('utf-8')
                        await websocket.send_json({
                            "type": "audio_chunk",
                            "payload": {
                                "text": remaining_clause,
                                "audio_base64": b64_audio,
                                "format": "wav",
                                "sample_rate": piper_tts.sample_rate
                            }
                        })

            if not sent_face_embodiment and full_response.strip():
                emb = infer_face_embodiment(full_response, feeling=feeling)
                await manager.broadcast({
                    "type": "embodiment",
                    "expression": emb.get("expression"),
                    "gesture": emb.get("gesture"),
                    "state": "speaking",
                    "duration": 4.0,
                    "source": "llm",
                })

            # After stream ends, broadcast full assistant message to sync other devices
            await manager.broadcast({"type": "message", "role": "assistant", "content": full_response})
            await websocket.send_json({"type": "chat_done"})
            await manager.broadcast({"type": "embodiment", "state": "idle", "source": "llm"})
        except asyncio.CancelledError:
            print(f"[WS] Response generation cancelled (Interruption / Barge-in)")
            await websocket.send_json({"type": "chat_cancelled"})
        finally:
            unlock_training()

    try:
        while True:
            # Handle incoming messages (bidirectional interaction: text and binary)
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break

            if "bytes" in message and message["bytes"]:
                # Raw PCM audio bytes from mic
                raw_chunk = message["bytes"]
                event, speech_bytes, prob = vad.process_chunk(raw_chunk)

                if event == "speech_start":
                    await cancel_active_task()
                    await websocket.send_json({"type": "vad_event", "status": "speech_started", "prob": prob})

                elif event == "speech_end" and speech_bytes:
                    await websocket.send_json({"type": "vad_event", "status": "speech_ended"})
                    # Transcribe completed audio
                    wav_bytes = vad.pcm_to_wav_bytes(speech_bytes)
                    loop = asyncio.get_running_loop()
                    transcribed_text = await loop.run_in_executor(None, transcribe_audio_bytes, wav_bytes)
                    if transcribed_text and transcribed_text.strip():
                        print(f"[WS Voice] Transcribed: {transcribed_text}")
                        await websocket.send_json({"type": "speech_transcribed", "text": transcribed_text})
                        await cancel_active_task()
                        active_chat_task = asyncio.create_task(handle_streaming_response({
                            "query": transcribed_text,
                            "language": "en-US",
                        }, stream_audio=True))

            elif "text" in message and message["text"]:
                data = json.loads(message["text"])
                msg_type = data.get("type")

                # 1. Handle Explicit Interruption
                if msg_type == "interrupt":
                    await cancel_active_task()
                    await websocket.send_json({"type": "interrupt_ack"})

                # 2. Handle Base64 Encoded Audio Frame
                elif msg_type == "audio_frame":
                    payload = data.get("payload", {})
                    b64_data = payload.get("data", "")
                    if b64_data:
                        raw_chunk = base64.b64decode(b64_data)
                        event, speech_bytes, prob = vad.process_chunk(raw_chunk)

                        if event == "speech_start":
                            await cancel_active_task()
                            await websocket.send_json({"type": "vad_event", "status": "speech_started", "prob": prob})

                        elif event == "speech_end" and speech_bytes:
                            await websocket.send_json({"type": "vad_event", "status": "speech_ended"})
                            wav_bytes = vad.pcm_to_wav_bytes(speech_bytes)
                            loop = asyncio.get_running_loop()
                            lang = payload.get("language", "en-US")
                            api_key = payload.get("api_key", None)
                            transcribed_text = await loop.run_in_executor(None, transcribe_audio_bytes, wav_bytes, lang, api_key)
                            if transcribed_text and transcribed_text.strip():
                                print(f"[WS Voice] Transcribed: {transcribed_text}")
                                await websocket.send_json({"type": "speech_transcribed", "text": transcribed_text})
                                await cancel_active_task()
                                active_chat_task = asyncio.create_task(handle_streaming_response({
                                    "query": transcribed_text,
                                    "language": lang,
                                    "assistant_name": payload.get("assistant_name", "Assistant"),
                                    "llm_provider": payload.get("llm_provider", "local"),
                                    "llm_model": payload.get("llm_model", "llama-3"),
                                    "api_key": api_key or "",
                                }, stream_audio=payload.get("stream_audio", True)))

                # 3. Handle Chat Queries
                elif msg_type == "chat_query":
                    query_data = data.get("payload", {})
                    stream_audio = data.get("stream_audio", False)
                    await cancel_active_task()
                    active_chat_task = asyncio.create_task(handle_streaming_response(query_data, stream_audio=stream_audio))

                # 4. Handle Keep-Alive
                elif msg_type == "ping":
                    await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WS Error: {e}")
    finally:
        if active_chat_task and not active_chat_task.done():
            active_chat_task.cancel()
        manager.disconnect(websocket)

@app.on_event("startup")
async def startup_event():
    auto_engine.start()
    _write_discovery_file()

def _write_discovery_file():
    """Record the port this backend runs on so local tools (mcp_server.py) can find it."""
    try:
        port = int(os.getenv("PORT", backend_port))
        path = os.path.join(os.path.expanduser("~"), ".kruboo", "backend.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump({"port": port, "pid": os.getpid()}, f)
    except Exception as e:
        print(f"Could not write backend discovery file: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    pass

# ── LiteRT-LM Model Management ────────────────────────────────────────────

@app.get("/litert/status")
async def litert_status():
    """Check LiteRT-LM engine status and model availability."""
    from agents.local_llm import LocalLLM
    from agents.litert_downloader import model_exists, get_model_path
    import os
    info = LocalLLM.get_engine_info()
    model_path = get_model_path()
    model_size = os.path.getsize(model_path) if os.path.exists(model_path) else 0
    return {
        "engine": info["engine"],
        "litert_model_downloaded": model_exists(),
        "litert_model_path": model_path,
        "litert_model_size_mb": round(model_size / (1024 * 1024), 1),
        "litert_venv_available": info["litert_venv_available"],
        "gguf_available": info["gguf_available"],
    }

@app.post("/litert/download")
async def litert_download(background_tasks: BackgroundTasks):
    """Start downloading the LiteRT-LM Gemma 4 E2B model in the background."""
    from agents.litert_downloader import model_exists, download_model
    if model_exists():
        return {"status": "already_downloaded", "message": "Gemma 4 E2B model is already downloaded."}
    
    background_tasks.add_task(download_model)
    return {"status": "downloading", "message": "Gemma 4 E2B model download started in background."}

# ── Chat History Endpoints ─────────────────────────────────────────────────

async def verify_sync_token(x_sync_token: str = Header(None), request: Request = Request):
    # Allow localhost without token for the primary app
    client_host = request.client.host
    if client_host in LOOPBACK_HOSTS:
        return True

    if not x_sync_token or not sync_manager.verify_token(x_sync_token):
        raise HTTPException(status_code=401, detail="Invalid Sync Token. Please link your device using the pairing code.")
    return True

@app.get("/embodiment/capabilities", dependencies=[Depends(verify_sync_token)])
async def embodiment_capabilities():
    return {**EMBODIMENT_CAPABILITIES, "connected_clients": len(manager.active_connections)}

@app.post("/embodiment/event", dependencies=[Depends(verify_sync_token)])
async def embodiment_event(evt: EmbodimentEvent):
    payload = evt.model_dump(exclude_none=True)
    await manager.broadcast({"type": "embodiment", "payload": payload})
    return {"ok": True, "delivered_to": len(manager.active_connections)}

@app.get("/chats", dependencies=[Depends(verify_sync_token)])
async def list_chat_sessions():
    """Return a summary of every past conversation, newest first."""
    sessions = memory.get_all_chat_sessions()
    return {"chats": sessions}

@app.get("/chats/{chat_id}/messages", dependencies=[Depends(verify_sync_token)])
async def get_chat_messages(chat_id: str):
    """Return all messages for a specific chat session."""
    messages = memory.get_history(chat_id, limit=10000)
    return {"messages": messages}

@app.delete("/chats/{chat_id}", dependencies=[Depends(verify_sync_token)])
async def delete_chat_session(chat_id: str):
    """Permanently delete all messages for a chat session."""
    memory.clear_history(chat_id)
    return {"status": "ok", "chat_id": chat_id}

@app.get("/sync/status")
async def get_sync_status(request: Request):
    client_host = request.client.host
    is_local = client_host in ("127.0.0.1", "localhost", "::1")
    return {
        "status": "online",
        "local_ip": sync_manager.get_local_ip(),
        "pairing_token": sync_manager.sync_token if is_local else "****",
        "pairing_qr": sync_manager.get_pairing_qr_base64() if is_local else None
    }

class QueryRequest(BaseModel):
    query: str
    is_voice: bool = False
    language: str = "English"
    assistant_name: str = "Assistant"
    llm_provider: str = "local"
    llm_model: str = "llama-3"
    api_key: str = ""
    allow_web_search: bool = True
    feeling: str = "professional"
    image: str = None
    privacy_mode: bool = False
    custom_base_url: str = ""

class QueryResponse(BaseModel):
    response: str
    action_taken: str = None

@app.get("/")
def read_root():
    return {"status": "AI Assistant Backend is Running", "service": "kruboo"}

@app.get("/auth/gmail")
async def authenticate_gmail():
    success, message = _gmail_plugin.authenticate()
    if success:
        return {"status": "success", "message": message}
    else:
        return {"status": "error", "message": message}

@app.get("/auth/calendar")
async def authenticate_calendar():
    success, message = _calendar_plugin.authenticate()
    if success:
        return {"status": "success", "message": message}
    else:
        return {"status": "error", "message": message}

@app.post("/transcribe", dependencies=[Depends(verify_sync_token)])
async def process_audio(file: UploadFile = File(...), language: str = Form("en-US"), api_key: str = Form(None)):
    try:
        audio_bytes = await file.read()
        transcription = transcribe_audio_bytes(audio_bytes, language, api_key)
        return {"text": transcription}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query", response_model=QueryResponse, dependencies=[Depends(verify_sync_token)])
async def process_query(request: QueryRequest):
    lock_training()
    try:
        import asyncio
        await manager.broadcast({
            "type": "embodiment",
            "state": "thinking",
            "gesture": "thinking",
            "duration": 3.0,
            "source": "llm",
        })
        loop = asyncio.get_event_loop()
        response_text, action = await loop.run_in_executor(
            None,
            lambda: handle_user_query(
                query=request.query,
                language=request.language,
                assistant_name=request.assistant_name,
                provider=request.llm_provider,
                model=request.llm_model,
                api_key=request.api_key,
                allow_web_search=request.allow_web_search,
                feeling=request.feeling,
                image=request.image,
                privacy_mode=request.privacy_mode
            )
        )
        emb = infer_face_embodiment(response_text, feeling=request.feeling)
        await manager.broadcast({
            "type": "embodiment",
            "expression": emb.get("expression"),
            "gesture": emb.get("gesture"),
            "state": "idle",
            "duration": 4.0,
            "source": "llm",
        })
        # Broadcast to other devices
        await manager.broadcast({"type": "message", "role": "user", "content": request.query})
        await manager.broadcast({"type": "message", "role": "assistant", "content": response_text})
        
        return QueryResponse(response=response_text, action_taken=action)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        unlock_training()

class DetectObjectsRequest(BaseModel):
    image: str

@app.post("/detect_objects_local", dependencies=[Depends(verify_sync_token)])
async def detect_objects_local_endpoint(request: DetectObjectsRequest):
    try:
        import asyncio
        loop = asyncio.get_event_loop()
        result_text = await loop.run_in_executor(None, detect_objects_locally, request.image)
        # Broadcast the local action to other sync channels
        await manager.broadcast({"type": "message", "role": "assistant", "content": result_text})
        return {"response": result_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/stream_query", dependencies=[Depends(verify_sync_token)])
async def process_query_stream(request: QueryRequest):
    print(f"DEBUG: Processing stream query: {request.query} (Provider: {request.llm_provider})")
    # Broadcast user message first
    await manager.broadcast({"type": "message", "role": "user", "content": request.query})
    await manager.broadcast({
        "type": "embodiment",
        "state": "thinking",
        "gesture": "thinking",
        "duration": 3.0,
        "source": "llm",
    })
    
    async def broadcast_wrapper():
        lock_training()
        try:
            full_response = ""
            sent_face_embodiment = False
            async for chunk in stream_user_query(
                query=request.query,
                language=request.language,
                assistant_name=request.assistant_name,
                provider=request.llm_provider,
                model=request.llm_model,
                api_key=request.api_key,
                allow_web_search=request.allow_web_search,
                feeling=request.feeling,
                image=request.image,
                privacy_mode=request.privacy_mode,
                custom_base_url=request.custom_base_url
            ):
                # Try to extract content from chunk if it's JSON
                try:
                    # Handle both bytes and strings
                    chunk_str = chunk.decode() if isinstance(chunk, bytes) else chunk
                    data = json.loads(chunk_str.replace('data: ', '').strip())
                    if 'token' in data:
                        full_response += data['token']
                    emb = data.get("embodiment")
                    if emb and not sent_face_embodiment:
                        sent_face_embodiment = True
                        await manager.broadcast({
                            "type": "embodiment",
                            "expression": emb.get("expression"),
                            "gesture": emb.get("gesture"),
                            "state": "speaking",
                            "duration": 4.0,
                            "source": "llm",
                        })
                except:
                    pass
                yield chunk
            
            if not sent_face_embodiment and full_response.strip():
                emb = infer_face_embodiment(full_response, feeling=request.feeling)
                await manager.broadcast({
                    "type": "embodiment",
                    "expression": emb.get("expression"),
                    "gesture": emb.get("gesture"),
                    "state": "idle",
                    "duration": 4.0,
                    "source": "llm",
                })
            else:
                await manager.broadcast({"type": "embodiment", "state": "idle", "source": "llm"})
            # After stream ends, broadcast full assistant message
            await manager.broadcast({"type": "message", "role": "assistant", "content": full_response})
        finally:
            unlock_training()

    return StreamingResponse(broadcast_wrapper(), media_type="application/x-ndjson")
    
@app.get("/memory/facts", dependencies=[Depends(verify_sync_token)])
async def get_memories(category: str = None):
    try:
        facts = memory.get_all_facts(category)
        return {"facts": facts}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/memory/facts", dependencies=[Depends(verify_sync_token)])
async def add_memory(request: dict):
    try:
        fact = request.get("fact")
        category = request.get("category", "general")
        if not fact:
            raise HTTPException(status_code=400, detail="Fact is required")
        memory.save_fact(fact, category)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/memory/facts/{fact_id}", dependencies=[Depends(verify_sync_token)])
async def delete_memory(fact_id: int):
    try:
        memory.delete_fact(fact_id)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Alias endpoints for /memories (expected by mobile and native clients)
@app.get("/memories", dependencies=[Depends(verify_sync_token)])
async def get_memories_alias(category: str = None):
    try:
        facts = memory.get_all_facts(category)
        return {"memories": facts}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/memories", dependencies=[Depends(verify_sync_token)])
async def add_memory_alias(request: dict):
    try:
        fact = request.get("fact")
        category = request.get("category", "general")
        if not fact:
            raise HTTPException(status_code=400, detail="Fact is required")
        memory.save_fact(fact, category)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/memories/{fact_id}", dependencies=[Depends(verify_sync_token)])
async def delete_memory_alias(fact_id: int):
    try:
        memory.delete_fact(fact_id)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/automations", dependencies=[Depends(verify_sync_token)])
async def get_all_automations(device: str = None):
    automations = memory.get_automations()
    if device:
        automations = [a for a in automations if a.get('device') == device]
    return {"automations": automations}

@app.post("/automations", dependencies=[Depends(verify_sync_token)])
async def create_automation(request: dict):
    try:
        memory.add_automation(
            request['name'],
            request['trigger_type'],
            request['trigger_config'],
            request['action_type'],
            request['action_config'],
            request.get('device', 'both')
        )
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/automations/{auto_id}", dependencies=[Depends(verify_sync_token)])
async def delete_automation_endpoint(auto_id: int):
    try:
        memory.delete_automation(auto_id)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# --- Plugin Management Endpoints ---
@app.get("/plugins", dependencies=[Depends(verify_sync_token)])
async def list_plugins():
    try:
        plugins = memory.list_plugins()
        return {"plugins": plugins}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/plugins/activate", dependencies=[Depends(verify_sync_token)])
async def activate_plugin_endpoint(request: dict):
    try:
        name = request.get("name")
        if not name:
            raise HTTPException(status_code=400, detail="Plugin name required")
        memory.activate_plugin(name)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/plugins/deactivate", dependencies=[Depends(verify_sync_token)])
async def deactivate_plugin_endpoint(request: dict):
    try:
        name = request.get("name")
        if not name:
            raise HTTPException(status_code=400, detail="Plugin name required")
        memory.deactivate_plugin(name)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# --- IoT Connector Endpoints ---
from tools.iot_connector_manager import IoTConnectorManager
iot_manager = IoTConnectorManager()

@app.get("/iot/connectors", dependencies=[Depends(verify_sync_token)])
async def get_iot_connectors():
    return {"connectors": iot_manager.get_available_connectors()}

@app.get("/iot/active", dependencies=[Depends(verify_sync_token)])
async def get_active_iot_connectors():
    active = iot_manager.get_active_connectors()
    return {"active": active, "active_connectors": active}

@app.post("/iot/activate", dependencies=[Depends(verify_sync_token)])
async def activate_iot_connector(request: dict):
    vendor_id = request.get("vendor_id")
    config_data = request.get("config") or request.get("config_data") or {}
    return iot_manager.activate_connector(vendor_id, config_data)

@app.post("/iot/dispatch", dependencies=[Depends(verify_sync_token)])
async def dispatch_iot_command(request: dict):
    device_name = request.get("device_name", "")
    action = request.get("action", "")
    value = request.get("value")
    result = iot_manager.dispatch_command(device_name, action, value)
    return {"status": "success", "result": result}

# --- Unified Settings Endpoints (Desktop & Mobile Sync) ---
@app.get("/settings", dependencies=[Depends(verify_sync_token)])
async def get_unified_settings():
    raw = memory.get_setting("unified_settings")
    if raw:
        try:
            return {"settings": json.loads(raw)}
        except Exception:
            pass
    return {"settings": {}}

@app.post("/settings", dependencies=[Depends(verify_sync_token)])
async def save_unified_settings(data: dict):
    existing_raw = memory.get_setting("unified_settings")
    merged = {}
    if existing_raw:
        try:
            merged = json.loads(existing_raw)
        except Exception:
            merged = {}
    incoming = data.get("settings") if isinstance(data.get("settings"), dict) else data
    merged.update(incoming)
    memory.set_setting("unified_settings", json.dumps(merged))
    return {"status": "success", "settings": merged}

# --- General Settings Endpoints ---
@app.get("/settings/workspace", dependencies=[Depends(verify_sync_token)])
async def get_workspace_setting():
    path = memory.get_setting("allowed_workspace_dir")
    return {"allowed_workspace_dir": path or ""}

@app.post("/settings/workspace", dependencies=[Depends(verify_sync_token)])
async def update_workspace_setting(data: dict):
    path = data.get("allowed_workspace_dir", "").strip()
    if path:
        abs_path = os.path.abspath(path)
        memory.set_setting("allowed_workspace_dir", abs_path)
        return {"status": "success", "allowed_workspace_dir": abs_path}
    else:
        memory.set_setting("allowed_workspace_dir", "")
        return {"status": "success", "allowed_workspace_dir": ""}

@app.post("/run_command", dependencies=[Depends(verify_sync_token)])
async def run_command_endpoint(data: dict):
    import shlex
    import subprocess
    from tools.system_tools import (
        open_application, close_application, get_time, get_weather,
        get_system_stats, control_media, take_note
    )
    from plugins.desktop_agent import DesktopAgent

    # 1. Explicit allowlist of structured actions
    action = (data.get("action") or "").strip().lower()
    params = data.get("params") if isinstance(data.get("params"), dict) else {}

    # Backwards-compatibility: map safe proposed commands into allowlisted actions/binaries
    raw_cmd = (data.get("command") or "").strip()
    if not action and raw_cmd:
        # Reject any shell chaining, subshells, redirection, or inline code execution
        forbidden_chars = [";", "&", "|", "`", "$", "(", ")", ">", "<", "\n", "\r"]
        if any(ch in raw_cmd for ch in forbidden_chars):
            return {
                "success": False,
                "error": "Security Exception: Shell operators, subshells, and command chaining are not permitted. Only allowlisted actions are allowed.",
                "stdout": "",
                "stderr": ""
            }
        try:
            argv = shlex.split(raw_cmd)
        except ValueError as e:
            return {
                "success": False,
                "error": f"Security Exception: Malformed command arguments ({e}).",
                "stdout": "",
                "stderr": ""
            }

        if not argv:
            return {"success": False, "error": "Empty command.", "stdout": "", "stderr": ""}

        binary = argv[0]
        args = argv[1:]

        # Strict read-only / safe binary allowlist (executed with shell=False)
        ALLOWED_BINARIES = {
            "date": [],
            "uptime": [],
            "whoami": [],
            "pwd": [],
            "ls": ["-l", "-a", "-la", "-lh", "-1"],
            "df": ["-h"],
            "du": ["-sh"],
            "uname": ["-a", "-s", "-r", "-m"],
            "sw_vers": [],
            "git": ["status", "branch", "log", "diff", "--version"],
        }

        if binary in ("open", "xdg-open") and len(args) == 1 and args[0].startswith(("http://", "https://")):
            out = open_application(args[0])
            return {"success": True, "stdout": str(out), "stderr": "", "error": ""}

        if binary not in ALLOWED_BINARIES:
            return {
                "success": False,
                "error": f"Security Exception: '{binary}' is not in the command allowlist. Allowed actions: {', '.join(sorted(ALLOWED_BINARIES.keys()))}, or structured system actions (get_time, get_system_stats, open_url, open_app, close_app, organize_directory, list_open_windows).",
                "stdout": "",
                "stderr": ""
            }

        allowed_sub = ALLOWED_BINARIES[binary]
        if binary == "git":
            if not args or args[0] not in allowed_sub or any(a.startswith("-c") or a.startswith("--exec") for a in args):
                return {
                    "success": False,
                    "error": f"Security Exception: Only read-only git subcommands ({', '.join(allowed_sub)}) are permitted.",
                    "stdout": "",
                    "stderr": ""
                }
        else:
            for a in args:
                if a.startswith("-") and a not in allowed_sub:
                    return {
                        "success": False,
                        "error": f"Security Exception: Flag '{a}' is not permitted for '{binary}'.",
                        "stdout": "",
                        "stderr": ""
                    }
                if ".." in a or a.startswith("/etc") or a.startswith("/root") or a.startswith("/var"):
                    return {
                        "success": False,
                        "error": "Security Exception: Restricted path argument.",
                        "stdout": "",
                        "stderr": ""
                    }

        try:
            res = subprocess.run(argv, shell=False, capture_output=True, text=True, timeout=15)
            return {
                "success": res.returncode == 0,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "error": "" if res.returncode == 0 else f"Exit code {res.returncode}"
            }
        except Exception as e:
            return {"success": False, "error": str(e), "stdout": "", "stderr": ""}

    # 2. Structured Action Allowlist Dispatch
    ALLOWED_ACTIONS = {
        "get_time": lambda p: get_time(),
        "get_system_stats": lambda p: get_system_stats(),
        "get_weather": lambda p: get_weather(p.get("location", "current location")),
        "open_app": lambda p: open_application(p.get("target", "")),
        "close_app": lambda p: close_application(p.get("target", "")),
        "control_media": lambda p: control_media(p.get("command", "play"), p.get("query", "")),
        "take_note": lambda p: take_note(p.get("note", "")),
        "list_open_windows": lambda p: DesktopAgent().list_open_windows(),
        "organize_directory": lambda p: DesktopAgent().organize_directory(p.get("directory")),
    }

    if action not in ALLOWED_ACTIONS:
        return {
            "success": False,
            "error": f"Security Exception: Action '{action}' is not in the allowlist ({', '.join(sorted(ALLOWED_ACTIONS.keys()))}).",
            "stdout": "",
            "stderr": ""
        }

    try:
        output = ALLOWED_ACTIONS[action](params)
        return {"success": True, "stdout": str(output), "stderr": "", "error": ""}
    except Exception as e:
        return {"success": False, "error": str(e), "stdout": "", "stderr": ""}

async def verify_local_client(request: Request):
    client_host = request.client.host if request.client else ""
    if client_host not in ("127.0.0.1", "localhost", "::1"):
        raise HTTPException(status_code=403, detail="This security setting can only be modified locally.")
    return True

# --- Security Endpoints ---
@app.post("/security/set_passcode", dependencies=[Depends(verify_local_client)])
async def set_passcode(data: dict):
    passcode = data.get("passcode")
    if not passcode: return {"status": "error", "message": "Passcode required"}
    import hashlib
    hashed = hashlib.sha256(passcode.encode()).hexdigest()
    memory.set_passcode(hashed)
    return {"status": "success"}

@app.post("/security/verify_passcode")
async def verify_passcode(data: dict):
    passcode = data.get("passcode")
    stored_hash = memory.get_passcode()
    if not stored_hash: return {"status": "success", "message": "No passcode set"}
    import hashlib
    current_hash = hashlib.sha256(passcode.encode()).hexdigest()
    if current_hash == stored_hash:
        return {"status": "success"}
    return {"status": "error", "message": "Invalid passcode"}

@app.get("/security/status")
async def security_status():
    stored_hash = memory.get_passcode()
    return {"is_locked": stored_hash is not None}

@app.post("/upload_voice", dependencies=[Depends(verify_sync_token)])
async def upload_voice(file: UploadFile = File(...)):
    try:
        os.makedirs("voices", exist_ok=True)
        file_path = os.path.join("voices", "user_voice.wav")
        with open(file_path, "wb") as buffer:
            import shutil
            shutil.copyfileobj(file.file, buffer)
        # Clear cached voice ID to force re-cloning on next TTS request
        memory.set_setting("elevenlabs_voice_id", "")
        return {"success": True, "path": file_path}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload_avatar", dependencies=[Depends(verify_sync_token)])
async def upload_avatar(file: UploadFile = File(...)):
    try:
        os.makedirs("assets", exist_ok=True)
        file_path = os.path.join("assets", "assistant_avatar.png")
        with open(file_path, "wb") as buffer:
            import shutil
            shutil.copyfileobj(file.file, buffer)
        return {"success": True, "path": file_path}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/avatar")
async def get_avatar():
    try:
        file_path = os.path.join("assets", "assistant_avatar.png")
        if os.path.exists(file_path):
            from fastapi.responses import FileResponse
            return FileResponse(file_path)
        raise HTTPException(status_code=404, detail="Avatar not found")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload_pet", dependencies=[Depends(verify_sync_token)])
async def upload_pet(file: UploadFile = File(...), state: str = Form(...)):
    try:
        if state not in ["idle", "listening", "thinking", "speaking"]:
            raise HTTPException(status_code=400, detail="Invalid state")
        
        os.makedirs(os.path.join("assets", "pet"), exist_ok=True)
        
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in [".gif", ".png", ".jpg", ".jpeg", ".apng"]:
            raise HTTPException(status_code=400, detail="Unsupported image format")
        
        for old_ext in [".gif", ".png", ".jpg", ".jpeg", ".apng"]:
            old_file = os.path.join("assets", "pet", f"pet_{state}{old_ext}")
            if os.path.exists(old_file):
                os.remove(old_file)
                
        file_path = os.path.join("assets", "pet", f"pet_{state}{ext}")
        with open(file_path, "wb") as buffer:
            import shutil
            shutil.copyfileobj(file.file, buffer)
            
        return {"success": True, "path": f"/pet/{state}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/pet/{state}")
async def get_pet(state: str):
    try:
        pet_dir = os.path.join("assets", "pet")
        for ext in [".gif", ".png", ".jpg", ".jpeg", ".apng"]:
            file_path = os.path.join(pet_dir, f"pet_{state}{ext}")
            if os.path.exists(file_path):
                from fastapi.responses import FileResponse
                return FileResponse(file_path)
        raise HTTPException(status_code=404, detail="Pet avatar not found")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload_vrm", dependencies=[Depends(verify_sync_token)])
async def upload_vrm(file: UploadFile = File(...)):
    try:
        os.makedirs("assets", exist_ok=True)
        file_path = os.path.join("assets", "custom_avatar.vrm")
        with open(file_path, "wb") as buffer:
            import shutil
            shutil.copyfileobj(file.file, buffer)
        return {"success": True, "path": "/avatar_vrm"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/vrm_info")
async def get_vrm_info():
    try:
        file_path = os.path.join("assets", "custom_avatar.vrm")
        has_custom = os.path.exists(file_path)
        return {"has_custom": has_custom, "size": os.path.getsize(file_path) if has_custom else 0}
    except Exception as e:
        return {"has_custom": False, "error": str(e)}

@app.api_route("/avatar_vrm", methods=["GET", "HEAD"])
async def get_avatar_vrm():
    try:
        file_path = os.path.join("assets", "custom_avatar.vrm")
        if os.path.exists(file_path):
            from fastapi.responses import FileResponse
            return FileResponse(file_path, media_type="model/gltf-binary")
        raise HTTPException(status_code=404, detail="Custom VRM avatar not found")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/avatar_vrm", dependencies=[Depends(verify_sync_token)])
async def delete_avatar_vrm():
    try:
        file_path = os.path.join("assets", "custom_avatar.vrm")
        if os.path.exists(file_path):
            os.remove(file_path)
            return {"success": True, "message": "Custom VRM removed"}
        return {"success": True, "message": "No custom VRM found"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/tts", dependencies=[Depends(verify_sync_token)])
async def process_tts(request: dict):
    try:
        text = request.get("text", "")
        language = request.get("language", "en")
        
        if not text:
            raise HTTPException(status_code=400, detail="Text is required")

        # Tiered TTS Strategy: Cloud Cloning (ElevenLabs) > Local Cloning (XTTS) > Standard TTS (gTTS)
        voice_path = os.path.join("voices", "user_voice.wav")
        voice_mode = request.get("voiceMode") or request.get("voice_mode") or memory.get_setting("setting_voiceMode") or "offline"
        elevenlabs_key = request.get("elevenKey") or request.get("eleven_key") or memory.get_setting("setting_elevenKey") or os.getenv("ELEVEN_API_KEY")
        google_api_key = request.get("googleKey") or request.get("google_key") or memory.get_setting("setting_googleTtsKey") or os.getenv("GOOGLE_API_KEY")

        # 1. Cloud Cloning (Highest Quality, requires key) — skip for Sinhala (no si support in ElevenLabs)
        is_sinhala = "si" in language.lower()
        if voice_mode == "cloud" and os.path.exists(voice_path) and elevenlabs_key and not is_sinhala:
            try:
                print(f"Using ElevenLabs Voice Cloning for: {language}")
                
                # Dynamic Voice Registration Check
                voice_id = memory.get_setting("elevenlabs_voice_id")
                if not voice_id:
                    print("Registering voice sample to ElevenLabs...")
                    import requests
                    url = "https://api.elevenlabs.io/v1/voices/add"
                    headers = {"xi-api-key": elevenlabs_key}
                    files = {
                        "files": ("user_voice.wav", open(voice_path, "rb"), "audio/wav")
                    }
                    data = {
                        "name": "Kruuboo Voice Clone",
                        "description": "User voice clone created via Kruuboo AI Assistant Desktop"
                    }
                    r = requests.post(url, headers=headers, files=files, data=data)
                    if r.status_code == 200:
                        voice_id = r.json().get("voice_id")
                        if voice_id:
                            print(f"Voice cloned successfully. ID: {voice_id}")
                            memory.set_setting("elevenlabs_voice_id", voice_id)
                        else:
                            raise Exception("Could not find voice_id in ElevenLabs response.")
                    else:
                        raise Exception(f"ElevenLabs API error: {r.status_code} - {r.text}")
                
                from elevenlabs import generate, set_api_key
                set_api_key(elevenlabs_key)
                
                audio = generate(
                    text=text,
                    voice=voice_id,
                    model="eleven_multilingual_v2"
                )
                return StreamingResponse(io.BytesIO(audio), media_type="audio/mpeg")
            except Exception as e:
                print(f"ElevenLabs failed: {e}. Falling back...")

        # 2. Local Voice Cloning (Private, Offline) — skip for Sinhala (XTTS v2 has no si model)
        if voice_mode in ("local", "cloud") and os.path.exists(voice_path) and not is_sinhala:
            try:
                if not hasattr(app, "tts_model"):
                    print("Loading Local Voice Cloning Model (Coqui XTTS v2)...")
                    from TTS.api import TTS
                    import torch
                    device = "cuda" if torch.cuda.is_available() else "cpu"
                    if torch.backends.mps.is_available(): device = "mps"
                    app.tts_model = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device)
                
                print(f"Using Local Clone for: {language}")
                output_path = os.path.join("voices", "output.wav")
                
                import asyncio
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(
                    None,
                    lambda: app.tts_model.tts_to_file(
                        text=text,
                        speaker_wav=voice_path,
                        language="en",
                        file_path=output_path
                    )
                )
                return StreamingResponse(open(output_path, "rb"), media_type="audio/wav")
            except Exception as e:
                print(f"Local XTTS failed: {e}. Falling back...")

        # 2b. Ultra-Fast Local Neural TTS (Piper ONNX) — Sub-50ms latency
        if not is_sinhala and piper_tts.is_available:
            try:
                loop = asyncio.get_running_loop()
                wav_bytes = await loop.run_in_executor(None, piper_tts.synthesize_wav, text)
                if wav_bytes:
                    return StreamingResponse(io.BytesIO(wav_bytes), media_type="audio/wav")
            except Exception as e:
                print(f"Piper TTS error: {e}. Falling back...")

        # 3a. Sinhala: Google Cloud TTS (best quality for si) if GOOGLE_API_KEY is set
        if is_sinhala:
            if google_api_key:
                try:
                    import requests as _req
                    print("Using Google Cloud TTS for Sinhala...")
                    url = f"https://texttospeech.googleapis.com/v1/text:synthesize?key={google_api_key}"
                    payload = {
                        "input": {"text": text},
                        "voice": {
                            "languageCode": "si-LK",
                            "name": "si-LK-Standard-A",
                            "ssmlGender": "FEMALE"
                        },
                        "audioConfig": {"audioEncoding": "MP3"}
                    }
                    resp = _req.post(url, json=payload, timeout=15)
                    if resp.status_code == 200:
                        import base64
                        audio_content = base64.b64decode(resp.json()["audioContent"])
                        return StreamingResponse(io.BytesIO(audio_content), media_type="audio/mpeg")
                    else:
                        print(f"Google Cloud TTS failed ({resp.status_code}), falling back to gTTS...")
                except Exception as e:
                    print(f"Google Cloud TTS error: {e}. Falling back to gTTS...")

        # 3b. Standard Multilingual TTS via gTTS (free, supports Sinhala)
        tts_lang = "si" if is_sinhala else "en"
        print(f"Using gTTS for language: {tts_lang}")

        # Validate text is not empty after any potential unicode stripping
        clean_text = text.strip()
        if not clean_text:
            raise HTTPException(status_code=400, detail="Text is empty after sanitisation")
        
        from gtts import gTTS
        import tempfile
        
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            tts = gTTS(text=clean_text, lang=tts_lang, slow=False)
            tts.save(tmp.name)
            tmp_path = tmp.name
        
        def iterfile():
            try:
                with open(tmp_path, mode="rb") as file_like:
                    yield from file_like
            finally:
                # Clean up after streaming or on client disconnect/cancellation
                import os
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except Exception:
                        pass

        return StreamingResponse(iterfile(), media_type="audio/mpeg")
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
if __name__ == "__main__":
    import sys
    backend_port = int(os.getenv("PORT", 8000))
    _write_backend_discovery(backend_port)
    # Bind to 127.0.0.1 by default unless PAIRING_MODE=true or HOST is explicitly set
    pairing_enabled = os.getenv("PAIRING_MODE", "false").lower() in ("true", "1", "yes")
    bind_host = os.getenv("HOST", "0.0.0.0" if pairing_enabled else "127.0.0.1")
    if getattr(sys, "frozen", False):
        # Installed app (PyInstaller): "main:app" can't be re-imported by name, and
        # auto-reload only makes sense when running from source.
        uvicorn.run(app, host=bind_host, port=backend_port)
        sys.exit(0)
    should_reload = os.getenv("DEV_MODE", "false").lower() == "true"
    uvicorn.run(
        "main:app", 
        host=bind_host, 
        port=backend_port, 
        reload=should_reload, 
        reload_dirs=["."], 
        reload_excludes=[
            "voices/*", 
            "assets/*", 
            "notes/*", 
            "workspace/*", 
            "*.db", 
            "memory.db*", 
            "venv/*", 
            "__pycache__/*", 
            "*.log",
            ".sync_config.json"
        ]
    )
