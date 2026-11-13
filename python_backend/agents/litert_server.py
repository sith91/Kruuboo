"""
LiteRT-LM Inference Server (subprocess)
Runs as a separate process under Python 3.11+ to handle LiteRT-LM inference.
Communicates with the main backend via stdin/stdout JSON messages.

Protocol:
  -> {"type": "generate", "prompt": "...", "query": "...", "system": "...", "messages": [...], "max_tokens": 512}
  <- {"type": "token", "text": "..."}
  <- {"type": "done"}

  -> {"type": "ping"}
  <- {"type": "pong"}

  -> {"type": "shutdown"}
"""
import sys
import json
import re
import asyncio
import traceback

def _extract_text(chunk):
    """Extract text from chunk (string, dict, or object)."""
    if isinstance(chunk, str):
        return chunk
    if isinstance(chunk, dict):
        content = chunk.get("content", [])
        if isinstance(content, list) and content:
            first = content[0]
            if isinstance(first, dict):
                return first.get("text", "")
            return str(first)
        elif isinstance(content, str):
            return content
        return chunk.get("text", "")
    if hasattr(chunk, "text"):
        return chunk.text
    return ""

def _send(obj):
    """Send a JSON message to stdout."""
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()

def main():
    model_path = sys.argv[1] if len(sys.argv) > 1 else None
    if not model_path:
        _send({"type": "error", "message": "No model path provided"})
        sys.exit(1)

    _send({"type": "status", "message": f"Loading LiteRT-LM model: {model_path}"})

    try:
        import litert_lm
        engine = litert_lm.Engine(model_path)
        if hasattr(engine, "__enter__"):
            engine.__enter__()
        _send({"type": "ready", "message": "LiteRT-LM engine loaded"})
    except Exception as e:
        _send({"type": "error", "message": f"Failed to load engine: {e}"})
        sys.exit(1)

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            _send({"type": "error", "message": f"Invalid JSON: {line}"})
            continue

        msg_type = msg.get("type")

        if msg_type == "ping":
            _send({"type": "pong"})

        elif msg_type == "generate":
            prompt = msg.get("prompt", "")
            query = msg.get("query", "")
            system_prompt = msg.get("system", "")
            messages = msg.get("messages", [])
            max_tokens = msg.get("max_tokens", 512)

            try:
                # 1. Determine conversation context & user message to avoid double-templating
                conv_messages = []
                user_text = ""

                # If structured messages are passed, construct native litert_lm messages
                if messages and isinstance(messages, list):
                    for m in messages:
                        r = m.get("role")
                        c = m.get("content", "")
                        if not c:
                            continue
                        if r == "system":
                            if hasattr(litert_lm, "Message") and hasattr(litert_lm.Message, "system"):
                                conv_messages.append(litert_lm.Message.system(c))
                        elif r == "user":
                            user_text = c
                            # If not the last message, add to history
                            if m != messages[-1]:
                                if hasattr(litert_lm, "Message") and hasattr(litert_lm.Message, "user"):
                                    conv_messages.append(litert_lm.Message.user(c))
                        elif r in ("assistant", "model"):
                            if hasattr(litert_lm, "Message") and hasattr(litert_lm.Message, "model"):
                                conv_messages.append(litert_lm.Message.model(c))

                if not user_text:
                    user_text = query if query else prompt

                # If user_text still contains raw Gemma or Phi markers from legacy prompt string,
                # strip them to prevent double-templating when passed into create_conversation
                if "<start_of_turn>" in user_text:
                    extracted_parts = re.findall(r"<start_of_turn>(?:user|model|system)\s*([\s\S]*?)<end_of_turn>", user_text)
                    if extracted_parts:
                        user_text = extracted_parts[-1].strip()
                    else:
                        user_text = re.sub(r"<start_of_turn>[a-z]*|<end_of_turn>", "", user_text).strip()
                elif "<|user|>" in user_text or "<|system|>" in user_text:
                    extracted_parts = re.findall(r"<\|(?:user|assistant|system)\|>\s*([\s\S]*?)<\|end\|>", user_text)
                    if extracted_parts:
                        user_text = extracted_parts[-1].strip()
                    else:
                        user_text = re.sub(r"<\|[a-z_]+\|>", "", user_text).strip()

                if system_prompt and not any(getattr(m, "role", "") == "system" for m in conv_messages):
                    if hasattr(litert_lm, "Message") and hasattr(litert_lm.Message, "system"):
                        conv_messages.insert(0, litert_lm.Message.system(system_prompt))
                    else:
                        user_text = f"{system_prompt}\n\n{user_text}"

                # Create conversation
                if hasattr(engine, "create_conversation"):
                    conv = engine.create_conversation(messages=conv_messages)
                    if hasattr(conv, "__enter__"):
                        conv.__enter__()
                else:
                    conv = engine

                # Send message and handle sync and async generators safely
                def _process_stream(stream_iter):
                    for chunk in stream_iter:
                        text = _extract_text(chunk)
                        if text:
                            _send({"type": "token", "text": text})

                async def _process_async_stream(async_iter):
                    async for chunk in async_iter:
                        text = _extract_text(chunk)
                        if text:
                            _send({"type": "token", "text": text})

                if hasattr(conv, "send_message"):
                    res = conv.send_message(user_text)
                    if hasattr(res, "__iter__") and not isinstance(res, (str, bytes, dict)):
                        _process_stream(res)
                    else:
                        text = _extract_text(res)
                        if text:
                            _send({"type": "token", "text": text})
                elif hasattr(conv, "send_message_async"):
                    res = conv.send_message_async(user_text)
                    if hasattr(res, "__aiter__"):
                        asyncio.run(_process_async_stream(res))
                    elif hasattr(res, "__iter__"):
                        _process_stream(res)
                    else:
                        text = _extract_text(res)
                        if text:
                            _send({"type": "token", "text": text})
                elif hasattr(engine, "generate"):
                    res = engine.generate(user_text)
                    text = _extract_text(res)
                    if text:
                        _send({"type": "token", "text": text})

                if hasattr(conv, "__exit__") and conv != engine:
                    conv.__exit__(None, None, None)

                _send({"type": "done"})

            except Exception as e:
                _send({"type": "error", "message": f"Generation error: {traceback.format_exc()}"})
                _send({"type": "done"})

        elif msg_type == "shutdown":
            _send({"type": "status", "message": "Shutting down"})
            break

    # Cleanup
    try:
        if hasattr(engine, "__exit__"):
            engine.__exit__(None, None, None)
    except:
        pass


if __name__ == "__main__":
    main()
