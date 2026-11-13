import os
import re as _re
from dotenv import load_dotenv
load_dotenv()

from tools.system_tools import open_application, close_application, conduct_app_activity, take_note, manage_files, get_time, get_weather, get_system_stats, control_media, messaging_tool, make_call, set_alarm, read_sms_messages
from plugins.universal_search import universal_research
from plugins.local_intelligence import LocalIntelligencePlugin
from agents.intent_parser import IntentParser
import json
from tools.memory_manager import MemoryManager

memory = MemoryManager()

# ---------------------------------------------------------------------------
# Privacy Utilities
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Provider Registry & Dynamic Model Routing
# ---------------------------------------------------------------------------
from agents.provider_registry import (
    find_provider,
    resolve_api_key,
    resolve_model_name,
    get_billing_portal,
    is_cloud_provider,
    _REGISTERED_PROVIDERS,
    ProviderConfig
)

# Cloud providers whose API calls will be subject to privacy filtering
_CLOUD_PROVIDERS = {p.name for p in _REGISTERED_PROVIDERS if p.is_cloud} | {a for p in _REGISTERED_PROVIDERS if p.is_cloud for a in p.aliases}

_PII_PATTERNS = [
    # Email addresses
    (_re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+'), '[EMAIL]'),
    # Phone numbers (international & local formats)
    (_re.compile(r'\+?\d[\d\s().\-]{7,}\d'), '[PHONE]'),
    # Explicit name introductions  ("my name is X", "I am X")
    (_re.compile(r'(?i)\b(my name is|i am|i\'m)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)'), r'\1 [NAME]'),
    # Family names  ("my wife is X", "my son X")
    (_re.compile(r"(?i)\b(my|our)\s+(wife|husband|daughter|son|mom|mother|dad|father|brother|sister|friend)'?s?\s+(name is|is named|is)\s+([A-Z][a-z]+)"), r'\1 \2\'s \3 [NAME]'),
    # Addresses / street numbers
    (_re.compile(r'\b\d{1,5}\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s+(Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct)\b'), '[ADDRESS]'),
]

def _scrub_pii(text: str) -> str:
    """Apply PII redaction patterns to a string before sending to a cloud API."""
    for pattern, replacement in _PII_PATTERNS:
        text = pattern.sub(replacement, text)
    return text

def _scrub_messages(messages: list) -> list:
    """Return a copy of the messages list with PII scrubbed from all content."""
    scrubbed = []
    for m in messages:
        scrubbed.append({"role": m["role"], "content": _scrub_pii(m["content"])})
    return scrubbed

# ---------------------------------------------------------------------------
# MEMORIZE tag cleanup
# ---------------------------------------------------------------------------
# Matches variants the local LLM may produce:
#   [MEMORIZE: text]  [MEMORIZE: text  (no closing bracket)  MEMORIZE: text
_MEMORIZE_RE = _re.compile(
    r'\[?MEMORIZE:\s*[^\]\n]*\]?',
    _re.IGNORECASE
)

def _clean_memorize_tags(text: str):
    """
    Strip all MEMORIZE tag variants from text.
    Returns (cleaned_text, first_fact_found_or_None).
    """
    first_fact = None
    match = _MEMORIZE_RE.search(text)
    if match:
        raw = match.group(0)
        # Extract the fact portion (strip leading tag keyword & brackets)
        fact_raw = _re.sub(r'^\[?MEMORIZE:\s*', '', raw, flags=_re.IGNORECASE).rstrip(']').strip()
        if fact_raw:
            first_fact = fact_raw
    cleaned = _MEMORIZE_RE.sub('', text).strip()
    return cleaned, first_fact

# ---------------------------------------------------------------------------
# 3D Face Embodiment Tag Extraction & Semantic Inference
# ---------------------------------------------------------------------------
_VALID_EXPRESSIONS = {"happy", "sad", "angry", "surprised", "relaxed", "neutral"}
_VALID_GESTURES = {"wave", "nod", "heart", "thinking"}
_FACE_TAG_RE = _re.compile(r'\[FACE:\s*([^\]]*)\]', _re.IGNORECASE)

def parse_face_tag(tag_body: str) -> dict:
    """Parse key=value pairs inside [FACE: expression=..., gesture=...]."""
    result = {}
    for part in tag_body.replace(";", ",").split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            k = k.strip().lower()
            v = v.strip().lower().strip("'\"")
            if k in ("expression", "emotion") and v in _VALID_EXPRESSIONS:
                result["expression"] = v
            elif k == "gesture" and v in _VALID_GESTURES:
                result["gesture"] = v
        else:
            v = part.strip().lower()
            if v in _VALID_EXPRESSIONS and "expression" not in result:
                result["expression"] = v
            elif v in _VALID_GESTURES and "gesture" not in result:
                result["gesture"] = v
    return result

def infer_face_embodiment(text: str, feeling: str = "professional") -> dict:
    """Infer facial expression and body gesture from LLM text and persona."""
    lower = (text or "").lower().strip()
    expression = "neutral"
    gesture = None

    if _re.match(r'^(hi|hello|hey|greetings|good morning|good afternoon|good evening|welcome|ayubowan)\b', lower):
        return {"expression": "happy", "gesture": "wave"}
    if _re.search(r'\b(thank|thanks|glad|pleasure|appreciate|grateful|love|care|wonderful)\b', lower):
        return {"expression": "happy", "gesture": "heart"}
    if _re.search(r'\b(sorry|apologize|unfortunately|afraid|sadly|regret)\b', lower):
        return {"expression": "sad", "gesture": "nod"}
    if _re.search(r'\b(wow|amazing|incredible|unbelievable|surprising|awesome)\b', lower):
        return {"expression": "surprised", "gesture": "nod"}
    if _re.search(r'\b(let\'s see|analyzing|considering|comparing|hmm|thinking|interesting question)\b', lower):
        return {"expression": "neutral", "gesture": "thinking"}
    if _re.match(r'^(yes|sure|of course|certainly|absolutely|definitely|got it|done|okay|alright)\b', lower):
        return {"expression": "happy", "gesture": "nod"}

    if feeling in ("energetic", "romantic"):
        expression = "happy"
        gesture = "nod"
    elif feeling == "lethargic":
        expression = "relaxed"
    elif feeling in ("sarcastic", "arrogant"):
        expression = "relaxed"
        gesture = "thinking"
    else:
        expression = "happy" if "!" in lower else "relaxed"
        gesture = "nod"

    out = {"expression": expression}
    if gesture:
        out["gesture"] = gesture
    return out

def extract_and_clean_face_tags(text: str, feeling: str = "professional") -> tuple:
    """Strip [FACE: ...] tags from text and return (cleaned_text, embodiment_dict)."""
    embodiment = {}
    for match in _FACE_TAG_RE.finditer(text or ""):
        parsed = parse_face_tag(match.group(1))
        embodiment.update(parsed)
    cleaned = _FACE_TAG_RE.sub("", text or "").lstrip()
    if not embodiment:
        embodiment = infer_face_embodiment(cleaned, feeling=feeling)
    return cleaned, embodiment

class FaceTagStreamFilter:
    """Real-time token stream filter that strips [FACE: ...] tags and extracts embodiment."""
    def __init__(self, feeling: str = "professional"):
        self.feeling = feeling
        self.buffer = ""
        self.in_tag = False
        self.emitted_embodiment = False
        self.collected_text = ""

    def push(self, token: str) -> tuple:
        """Return (clean_token_to_emit, embodiment_dict_or_None)."""
        if not token:
            return "", None
        self.buffer += token
        embodiment = None
        out_chunks = []

        while self.buffer:
            if not self.in_tag:
                idx = self.buffer.find("[")
                if idx == -1:
                    out_chunks.append(self.buffer)
                    self.buffer = ""
                else:
                    if idx > 0:
                        out_chunks.append(self.buffer[:idx])
                        self.buffer = self.buffer[idx:]
                    # Check if this could be [FACE:
                    upper_prefix = self.buffer.upper()
                    if upper_prefix.startswith("[FACE:"):
                        self.in_tag = True
                    elif len(self.buffer) < 6 and "[FACE:".startswith(upper_prefix):
                        # Wait for more characters to decide
                        break
                    else:
                        out_chunks.append(self.buffer[0])
                        self.buffer = self.buffer[1:]
            else:
                end_idx = self.buffer.find("]")
                if end_idx == -1:
                    if len(self.buffer) > 120:
                        # Malformed tag, flush
                        self.in_tag = False
                        out_chunks.append(self.buffer)
                        self.buffer = ""
                    break
                else:
                    tag_content = self.buffer[6:end_idx]
                    self.buffer = self.buffer[end_idx + 1:].lstrip(" ")
                    self.in_tag = False
                    parsed = parse_face_tag(tag_content)
                    if parsed:
                        embodiment = parsed
                        self.emitted_embodiment = True

        clean_text = "".join(out_chunks)
        self.collected_text += clean_text
        if not self.emitted_embodiment and len(self.collected_text.strip()) >= 28:
            embodiment = infer_face_embodiment(self.collected_text, feeling=self.feeling)
            self.emitted_embodiment = True
        return clean_text, embodiment

    def flush(self) -> tuple:
        rem = _FACE_TAG_RE.sub("", self.buffer)
        self.buffer = ""
        self.collected_text += rem
        embodiment = None
        if not self.emitted_embodiment and self.collected_text.strip():
            embodiment = infer_face_embodiment(self.collected_text, feeling=self.feeling)
            self.emitted_embodiment = True
        return rem, embodiment

# Plugin Registry
from plugins.google_connectors.gmail_plugin import GmailPlugin
_gmail_plugin = GmailPlugin()

from plugins.google_connectors.calendar_plugin import CalendarPlugin
_calendar_plugin = CalendarPlugin()

from plugins.browser_agent import BrowserAgent
_browser_agent = BrowserAgent(headless=False)

from plugins.desktop_agent import DesktopAgent
_desktop_agent = DesktopAgent()

try:
    from sinlingua.grammar_rule.grammar_main import GrammarMain as _SinLinguaGrammar
    _sinlingua_grammar = _SinLinguaGrammar()
except Exception:
    _sinlingua_grammar = None

# Memory state for transient session data
pending_media_queries = {}
pending_media_queries = {}
pending_platform_queries = {}  # Tracks song name awaiting platform clarification

# Locale code to human-readable language name map
LOCALE_LANGUAGE_MAP = {
    "en-US": "English",
    "en": "English",
    "english": "English",
    "si-LK": "Sinhala",
    "si": "Sinhala",
    "ta-IN": "Tamil",
    "ta": "Tamil",
}

def _resolve_claude_model(model_name: str) -> str:
    """Use the user's Claude model if it is a real model ID; otherwise the registry default."""
    name = (model_name or "").strip()
    # "claude-3" is a legacy settings placeholder, not a valid API model ID.
    if name.startswith("claude-") and name != "claude-3":
        return name
    return resolve_model_name("anthropic", None)

def _anthropic_text(data: dict) -> str:
    """Join the text blocks of a Messages API response.

    Current Claude models can return thinking blocks before the answer, and a
    refusal can return no content at all, so content[0]["text"] is not safe.
    """
    if not isinstance(data, dict) or "content" not in data:
        return f"Anthropic Error: {data}"
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    if not text and data.get("stop_reason") == "refusal":
        return "⚠️ The model declined to answer this request."
    return text

def _resolve_gemini_model(model_name: str) -> str:
    if not model_name:
        return "gemini-2.5-flash"
    if model_name.startswith("gemini"):
        return model_name
    return "gemini-2.5-flash"

def _resolve_kimi_model(model_name: str) -> str:
    if not model_name:
        return "moonshot-v1-8k"
    m = model_name.lower()
    if "moonshot" in m or "kimi" in m:
        return model_name
    return "moonshot-v1-8k"

def _get_env_api_key(provider: str) -> str:
    prov = (provider or "").lower()
    if prov == "gemini":
        return os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
    elif prov == "deepseek":
        return os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
    elif prov == "xai":
        return os.getenv("XAI_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
    elif prov == "anthropic":
        return os.getenv("ANTHROPIC_API_KEY") or ""
    elif prov in ["moonshot", "kimi"]:
        return os.getenv("MOONSHOT_API_KEY") or os.getenv("KIMI_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
    return os.getenv("OPENAI_API_KEY") or ""

def format_api_error(e: Exception, provider: str, model: str = "") -> str:
    err_str = str(e)
    err_lower = err_str.lower()
    prov_name = provider.capitalize() if provider else "AI Provider"
    model_name = model if model else "the selected model"

    # 1. 404 / Model Not Found / Unsupported Model
    if any(k in err_lower for k in ["404", "not found", "does not exist", "not supported for generatecontent", "model_not_found"]):
        return (
            f"⚠️ **Model Unavailable (404)**\n\n"
            f"The model `{model_name}` was not found or is no longer supported on {prov_name}.\n\n"
            f"💡 **Suggested Fix**: Open **Settings > Engine** and switch to an active model (such as **Gemini 2.5 Flash**, **GPT-4o Mini**, or an **Offline Local Model**)."
        )

    # 2. 503 / High Demand / Capacity / Server Unavailable
    if any(k in err_lower for k in ["503", "high demand", "temporarily unavailable", "overloaded", "capacity", "service unavailable"]):
        return (
            f"⚠️ **Service Overloaded (503)**\n\n"
            f"{prov_name}'s servers are temporarily experiencing high demand spikes.\n\n"
            f"💡 **Suggested Fix**: Please try again in a few moments, or temporarily switch to **OpenAI (GPT-4o Mini)**, **DeepSeek**, **Kimi (Moonshot)**, or **Local Offline Engine** in **Settings > Engine**."
        )

    # 3. 429 / Rate Limit / Quota Exceeded
    if any(k in err_lower for k in ["429", "rate limit", "resource_exhausted", "too many requests", "quota"]):
        return (
            f"⚠️ **Rate Limit Reached (429)**\n\n"
            f"The request limit or quota for {prov_name} has been reached.\n\n"
            f"💡 **Suggested Fix**: Wait a few moments before trying again, or switch to another provider or **Offline Local Model** in **Settings > Engine**."
        )

    # 4. 402 / Insufficient Balance / Billing / Credits Exhausted
    if any(k in err_lower for k in ["402", "insufficient balance", "insufficient_balance", "payment required", "billing"]):
        portal = get_billing_portal(prov_name)
        return (
            f"⚠️ **Insufficient Balance (402)**\n\n"
            f"Your {prov_name} account balance is exhausted.\n\n"
            f"💡 **Suggested Fix**: Top up your account at `{portal}`, or switch to a free tier or **Local Offline Engine** in **Settings > Engine**."
        )

    # 5. 401 / 403 / Invalid API Key / Unauthorized
    if any(k in err_lower for k in ["401", "403", "invalid api key", "unauthorized", "invalid_api_key", "forbidden", "permission_denied"]):
        return (
            f"⚠️ **Authentication Failed (401/403)**\n\n"
            f"The API key for {prov_name} is missing, invalid, or expired.\n\n"
            f"💡 **Suggested Fix**: Verify and update your API key in **Settings > Engine**, or select a Local Model that doesn't require an API key."
        )

    # 6. Local Server / Connection Refused (Ollama / Local LLM)
    if any(k in err_lower for k in ["connection refused", "failed to establish a new connection", "localhost:11434", "127.0.0.1:11434"]):
        return (
            f"⚠️ **Local Model Offline**\n\n"
            f"Could not connect to the local model service (Ollama).\n\n"
            f"💡 **Suggested Fix**: Ensure Ollama is running (`ollama serve`), or switch to a Cloud Provider in **Settings > Engine**."
        )

    # 7. Timeout
    if any(k in err_lower for k in ["timeout", "timed out"]):
        return (
            f"⚠️ **Request Timed Out**\n\n"
            f"The response from {prov_name} took too long to complete.\n\n"
            f"💡 **Suggested Fix**: Check your network connection or switch to a faster model (such as **Gemini 2.5 Flash** or **GPT-4o Mini**) in **Settings > Engine**."
        )

    return (
        f"⚠️ **AI Service Error**\n\n"
        f"{prov_name} error: {err_str}\n\n"
        f"💡 **Suggestion**: Try switching models or providers in **Settings > Engine** if this error continues."
    )

def extract_and_save_facts_rules(query: str):
    import re
    query_clean = query.strip().rstrip(".!?,")
    
    # 1. Relations: "my wife's name is Tania", "my daughter's name is Seriah"
    m = re.search(r"\b(?:my|our)\s+(wife|husband|daughter|son|mom|mother|dad|father|brother|sister|friend|dog|cat|pet)'s\s+name\s+is\s+([A-Za-z]+)", query_clean, re.IGNORECASE)
    if m:
        relation = m.group(1).lower()
        name = m.group(2).capitalize()
        fact = f"Your {relation}'s name is {name}."
        existing = memory.get_all_facts(category="personal")
        if not any(fact.lower() in f["fact"].lower() for f in existing):
            memory.save_fact(fact, category="personal")
            print(f"Rule-based Memory saved: {fact}")
            return
            
    # 2. Alternates: "my wife is named Tania"
    m = re.search(r"\b(?:my|our)\s+(wife|husband|daughter|son|mom|mother|dad|father|brother|sister|friend|dog|cat|pet)\s+is\s+named\s+([A-Za-z]+)", query_clean, re.IGNORECASE)
    if m:
        relation = m.group(1).lower()
        name = m.group(2).capitalize()
        fact = f"Your {relation}'s name is {name}."
        existing = memory.get_all_facts(category="personal")
        if not any(fact.lower() in f["fact"].lower() for f in existing):
            memory.save_fact(fact, category="personal")
            print(f"Rule-based Memory saved: {fact}")
            return

    # 3. Personal name: "my name is John"
    m = re.search(r"\bmy\s+name\s+is\s+([A-Za-z]+)", query_clean, re.IGNORECASE)
    if m:
        name = m.group(1).capitalize()
        fact = f"Your name is {name}."
        existing = memory.get_all_facts(category="personal")
        if not any(fact.lower() in f["fact"].lower() for f in existing):
            memory.save_fact(fact, category="personal")
            print(f"Rule-based Memory saved: {fact}")
            return


def handle_user_query(
    query: str,
    language: str = "English",
    assistant_name: str = "Assistant",
    provider: str = "openai",
    model: str = "gpt-3.5-turbo",
    api_key: str = "",
    allow_web_search: bool = True,
    chat_id: str = "default",
    feeling: str = "professional",
    image: str = None,
    privacy_mode: bool = False,
    custom_base_url: str = ""
) -> tuple[str, str]:
    """
    Realistic LLM reasoning loop. Supporting Universal Web Search Plugin (Deep Researcher).
    Uses LocalIntelligencePlugin for model-specific persona and tag steering.
    """
    
    # Rule-based Memory Fallback
    extract_and_save_facts_rules(query)
    
    # Retrieve persistent history (suppressed in privacy mode for cloud providers)
    is_cloud = is_cloud_provider(provider)
    if privacy_mode and is_cloud:
        history = []  # Don't send history to cloud in privacy mode
    else:
        history_limit = 6 if is_cloud else 4
        history = memory.get_history(chat_id, limit=history_limit)
    
    # Personal Memory Retrieval (Simple RAG) — suppressed in privacy mode for cloud
    memory_context = ""
    if not (privacy_mode and is_cloud):
        relevant_facts = memory.get_relevant_facts(query)
        if relevant_facts:
            facts_to_include = relevant_facts if is_cloud else relevant_facts[:3]
            memory_context = "\nPERSONAL CONTEXT (Memories):\n- " + "\n- ".join(facts_to_include)
    
    # Check for Voice Automations (Macros)
    autos = memory.get_automations()
    for auto in autos:
        if auto['trigger_type'] == 'voice' and auto['enabled']:
            trigger_phrase = auto['trigger_config'].get('phrase', '').lower()
            if trigger_phrase and trigger_phrase in query.lower():
                print(f"Voice Automation Triggered: {auto['name']}")
                from tools.automation_engine import AutomationEngine
                # We can reuse the execute_action logic or call it directly
                # For simplicity, we'll return a special result
                # but better is to actually run it here
                temp_engine = AutomationEngine() 
                temp_engine.execute_action(auto)
                return f"Automation '{auto['name']}' triggered successfully.", f"automation_{auto['id']}"

    # State interception for pending platform clarifications (e.g. "Spotify" or "YouTube Music")
    if pending_platform_queries.get(chat_id):
        original_track = pending_platform_queries[chat_id]
        query = f"play {original_track} on {query.strip()}"
        pending_platform_queries[chat_id] = None
    # State interception for pending app clarifications (e.g. which music app)
    elif pending_media_queries.get(chat_id):
        original_query = pending_media_queries[chat_id]
        query = f"play {original_query} on {query}"
        pending_media_queries[chat_id] = None

    # history already handled via memory manager
    # Contextual Follow-up for Missing Apps
    if history and "Would you like me to search for it on the internet?" in history[-1].get("content", ""):
        if query.lower().strip().strip(".!") in ["yes", "yeah", "yep", "sure", "ok", "okay", "please", "do it"]:
            import re
            match = re.search(r"Could not find (.+?)\. Would you", history[-1]["content"])
            if match:
                app_name = match.group(1)
                query = f"Search for {app_name}"

    query_lower = query.lower()
    
    # Sinhala Data Processing Layer (using SinLingua)
    if _sinlingua_grammar and "si" in language.lower():
        try:
            query = _sinlingua_grammar.convert(query)
            query_lower = query.lower()
        except Exception as e:
            print(f"SinLingua processing failed: {e}")

    # STT Correction Layer (Handles Vosk/Whisper mis-transcriptions)
    stt_fixes = {
        "not all all barnum of": "open",
        "all all barnum of": "open",
        "all all barnum": "open",
        "all been": "open",
        "up in": "open",
        "oh but": "open",
        "oh what a what's up": "open whatsapp",
        "what a what's up": "whatsapp",
        "what a whatsapp": "whatsapp",
        "open what's up": "open whatsapp",
        "open whats app": "open whatsapp",
        "whats app": "whatsapp",
        "what's up": "whatsapp",
        "fire fox": "firefox",
        "clothes": "close",
        "unbowed set up": "whatsapp",
        "and about to setup": "whatsapp",
        "linking park": "linkin park",
        "link in park": "linkin park",
        "inking park": "linkin park"
    }
    for bad, good in stt_fixes.items():
        if query_lower.startswith(bad + " "):
            query_lower = good + query_lower[len(bad):]
        if query_lower == bad:
            query_lower = good
        query_lower = query_lower.replace(f" {bad} ", f" {good} ")

    
    tool_result = None
    action = "chat_response"

    # Multimodal Vision Analysis Router
    if image:
        import base64
        import requests
        import re
        img_data = image
        if "base64," in img_data:
            img_data = img_data.split("base64,", 1)[1]
        
        response_text = ""
        prov_lower = provider.lower()
        
        if prov_lower == "local" or prov_lower == "ollama":
            # Try local Ollama vision endpoint
            try:
                ollama_model = "llava"
                if "3.2" in model:
                    ollama_model = "llama3.2-vision"
                elif model and model not in ["llama-3", "mistral"]:
                    ollama_model = model
                    
                payload = {
                    "model": ollama_model,
                    "messages": [
                        {
                            "role": "user",
                            "content": query,
                            "images": [img_data]
                        }
                    ],
                    "stream": False
                }
                r = requests.post("http://localhost:11434/api/chat", json=payload, timeout=20)
                if r.status_code == 200:
                    response_text = r.json()["message"]["content"]
            except Exception as e:
                print(f"Ollama local vision model query failed: {e}")
        
        provider_cfg = find_provider(provider)
        if prov_lower == "anthropic" and (api_key or resolve_api_key(provider)):
            key = api_key or os.getenv("ANTHROPIC_API_KEY")
            url = "https://api.anthropic.com/v1/messages"
            headers = {
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            }
            target_model = resolve_model_name("anthropic", model)
            payload = {
                "model": _resolve_claude_model(model),
                "max_tokens": 4096,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/jpeg",
                                    "data": img_data
                                }
                            },
                            {"type": "text", "text": query}
                        ]
                    }
                ]
            }
            try:
                r = requests.post(url, headers=headers, json=payload, timeout=30)
                response_text = _anthropic_text(r.json())
            except Exception as e:
                response_text = f"Anthropic Vision Error: {e}"
                
        elif prov_lower == "gemini" or (api_key or os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")):
            key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")
            if key:
                gem_model = _resolve_gemini_model(model)
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{gem_model}:generateContent?key={key}"
                headers = {"Content-Type": "application/json"}
                payload = {
                    "contents": [
                        {
                            "parts": [
                                {"text": query},
                                {
                                    "inlineData": {
                                        "mimeType": "image/jpeg",
                                        "data": img_data
                                    }
                                }
                            ]
                        }
                    ]
                }
                try:
                    r = requests.post(url, headers=headers, json=payload, timeout=30)
                    if r.status_code == 200:
                        response_text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    else:
                        raise Exception(f"Status {r.status_code}: {r.text}")
                except Exception as e:
                    pass

        elif ((provider_cfg and provider_cfg.is_openai_compatible and (api_key or resolve_api_key(provider))) or custom_base_url):
            key = api_key or resolve_api_key(provider)
            base_url = custom_base_url or (provider_cfg.base_url if provider_cfg else "https://api.openai.com/v1")
            url = f"{base_url.rstrip('/')}/chat/completions" if base_url else "https://api.openai.com/v1/chat/completions"
            headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
            target_model = resolve_model_name(provider, model)
            if "gpt" in target_model and "gpt-4" not in target_model:
                target_model = "gpt-4o"
            elif "moonshot" in target_model or "kimi" in target_model:
                target_model = "moonshot-v1-8k-vision-preview"
            payload = {
                "model": target_model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": query},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_data}"}}
                        ]
                    }
                ]
            }
            try:
                r = requests.post(url, headers=headers, json=payload, timeout=30)
                if r.status_code == 200:
                    response_text = r.json()["choices"][0]["message"]["content"]
                else:
                    response_text = f"{provider.capitalize()} Vision API Error (Status {r.status_code}): {r.text}"
            except Exception as e:
                response_text = f"{provider.capitalize()} Vision Error: {e}"
        
        if not response_text:
            # Free independent Pollinations AI Vision fallback
            url = "https://gen.pollinations.ai/v1/chat/completions"
            headers = {"Content-Type": "application/json"}
            payload = {
                "model": "openai",
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": query},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_data}"}}
                        ]
                    }
                ]
            }
            try:
                r = requests.post(url, headers=headers, json=payload, timeout=30)
                if r.status_code == 200:
                    response_text = r.json()["choices"][0]["message"]["content"]
                else:
                    response_text = f"Pollinations Vision API Error (Status {r.status_code}): {r.text}"
            except Exception as e:
                response_text = f"Vision Error: {e}"

        if "[MEMORIZE:" in response_text:
            match = re.search(r"\[MEMORIZE:\s*([^\]]*?)(?:\]|$)", response_text)
            if match:
                fact = match.group(1).strip()
                memory.save_fact(fact, category="personal")
            response_text = re.sub(r"\[MEMORIZE:.*?(?:\]|$)", "", response_text).strip()

        memory.add_message(chat_id, "user", f"[Sent an Image] {query}")
        memory.add_message(chat_id, "assistant", response_text)
        return response_text, "vision_analysis"

    search_keywords = ["search", "look up", "who is", "what is", "current price", "news info", "latest about", "check", "find", "research", "tell me about", "get details", "details about", "information", "info on", "explain", "how many", "what are"]
    
    # Smarter search detection: Skip research for greetings or short non-technical queries
    is_search_query = any(kw in query_lower for kw in search_keywords)
    greetings = ["hello", "hi", "hey", "how are you", "who are you", "what's up", "good morning", "good evening", "good afternoon"]
    is_greeting = any(query_lower.startswith(g) for g in greetings)
    
    should_search = (allow_web_search or is_search_query) and not is_greeting
    
    # Also skip if it's very short and doesn't have keywords
    if len(query.split()) < 3 and not is_search_query:
        should_search = False
    
    # Intent Parser: Handle multilingual system commands
    action_intent, target_val = IntentParser.parse(query, language)
    
    # Intercept screen insight to request Android MediaProjection capture
    if action_intent == "screen_insight":
        img_b64 = None
        try:
            from com.example.ai_assistant_app import BackendService
            img_b64 = BackendService.getScreenCaptureBase64()
        except Exception as e:
            print(f"Failed to capture screen: {e}")
        
        if img_b64:
            image = img_b64
            action_intent = None
        else:
            return "I couldn't capture your screen. Please make sure you have granted the required screen recording permission.", "screen_insight_failed"
            
    elif action_intent == "visual_interpreter":
        return "Opening camera. Please show me what you'd like me to look at.", "visual_interpreter"
        
    elif action_intent == "object_recognition":
        return "Opening camera to detect objects.", "object_recognition"

    # If a new media play command is detected at the parser level, clear any old pending states
    if action_intent == "media_play":
        pending_media_queries[chat_id] = None
        pending_platform_queries[chat_id] = None

    if action_intent:
        if action_intent == "app_activity":
            if isinstance(target_val, dict):
                app_name = target_val.get("app", "")
                act = target_val.get("action", "")
                details = target_val.get("details", "")
                tool_result = conduct_app_activity(app_name, act, details)
                action = f"app_activity: {app_name} -> {act}"
            else:
                tool_result = open_application(str(target_val))
                action = f"open_app: {target_val}"
        elif action_intent == "open_app":
            tool_result = open_application(target_val)
            action = f"open_app: {target_val}"
        elif action_intent == "close_app":
            tool_result = close_application(target_val)
            action = f"close_app: {target_val}"
        elif action_intent == "get_time":
            tool_result = get_time()
            action = "get_time"
        elif action_intent == "get_weather":
            loc = target_val if target_val else "current location"
            tool_result = get_weather(loc)
            action = f"get_weather: {loc}"
        elif action_intent == "get_system_stats":
            tool_result = get_system_stats()
            action = "get_system_stats"
        elif action_intent == "save_note":
            tool_result = take_note(target_val)
            action = f"save_note: {target_val}"
        elif action_intent == "hide_orb":
            return "Of course! I'll be right here in the tray if you need anything else.", "hide_orb"
        elif action_intent == "media_play":
            tool_result = control_media("play", target_val)
            if tool_result == "ASK_APP_CLARIFICATION":
                pending_media_queries[chat_id] = target_val
                tool_result = "Which application would you like to use? Spotify, Apple Music, or YouTube Music?"
            elif isinstance(tool_result, str) and tool_result.startswith("ASK_PLATFORM_FALLBACK:"):
                track_name = tool_result.split("ASK_PLATFORM_FALLBACK:", 1)[1]
                pending_platform_queries[chat_id] = track_name
                tool_result = f"I couldn't find '{track_name}' in your Apple Music library. Would you like me to search on Spotify or YouTube Music?"
            action = f"media_play: {target_val}"
        elif action_intent == "make_call":
            tool_result = make_call(target_val)
            action = f"make_call: {target_val}"
        elif action_intent == "set_alarm":
            parts = target_val.split(" ", 1)
            time_str = parts[0]
            msg = parts[1] if len(parts) > 1 else "Kruboo Alarm"
            tool_result = set_alarm(time_str, msg)
            action = f"set_alarm: {time_str}"
        elif action_intent == "read_sms":
            limit = 5
            try: limit = int(target_val)
            except: pass
            tool_result = read_sms_messages(limit)
            action = f"read_sms: {limit}"
        elif action_intent == "check_emails":
            category = "INBOX"
            if "promotion" in query_lower: category = "PROMOTIONS"
            elif "unread" in query_lower: category = "UNREAD"
            tool_result = _gmail_plugin.execute("check_emails", {"category": category})
            action = f"check_emails: {category}"
        elif action_intent == "get_calendar":
            events = _calendar_plugin.execute("list_events", {"limit": 5})
            if isinstance(events, list):
                if not events:
                    tool_result = "Your calendar is clear for the upcoming days."
                else:
                    lines = []
                    for e in events:
                        start = e['start'].get('dateTime', e['start'].get('date'))
                        lines.append(f"- {e.get('summary')} at {start}")
                    tool_result = "Here are your upcoming events:\n" + "\n".join(lines)
            else:
                tool_result = events # Error message
            action = "get_calendar"
        elif action_intent == "add_calendar":
            # Simple parsing of "Event Name at Time"
            parts = target_val.split(" at ", 1)
            summary = parts[0]
            # In a real app, we'd use LLM to parse ISO time. 
            # For now, we'll assume a simple format or use current time as placeholder
            import datetime
            start_time = datetime.datetime.utcnow().isoformat() + 'Z' 
            end_time = (datetime.datetime.utcnow() + datetime.timedelta(hours=1)).isoformat() + 'Z'
            tool_result = _calendar_plugin.execute("add_event", {"summary": summary, "start_time": start_time, "end_time": end_time})
            action = f"add_calendar: {summary}"
        elif action_intent == "send_message":
            if isinstance(target_val, dict):
                plat = target_val.get("platform", "whatsapp")
                rec = target_val.get("recipient", "")
                msg = target_val.get("message", "")
                tool_result = messaging_tool(plat, rec, msg)
                action = f"send_message: {plat} -> {rec}"
            else:
                plat = "whatsapp" if "whatsapp" in query_lower else "email" if any(e in query_lower for e in ["email", "gmail", "mail"]) else "viber" if "viber" in query_lower else "messaging"
                parts = str(target_val).split(" to ", 1)
                msg = parts[0]
                recipient = parts[1] if len(parts) > 1 else ""
                tool_result = messaging_tool(plat, recipient, msg)
                action = f"send_message: {target_val}"
        elif action_intent == "media_command":
            cmd = "pause"
            if "next" in query_lower or "skip" in query_lower: cmd = "next"
            elif "previous" in query_lower: cmd = "previous"
            tool_result = control_media(cmd)
            action = f"media_command: {cmd}"
        elif action_intent == "save_memory":
            category = "personal" if any(p in target_val.lower() for p in ["i ", "my ", "me ", "mine", "i'm"]) else "general"
            memory.save_fact(target_val, category=category)
            tool_result = f"I've remembered that in your {category} details: {target_val}"
            action = f"save_memory: {target_val}"
        elif action_intent == "iot_control":
            from tools.iot_connector_manager import IoTConnectorManager
            action_type = "on" if any(x in query_lower for x in ["on", "activate", "start"]) else "off"
            tool_result = IoTConnectorManager().dispatch_command(target_val, action_type)
            action = f"iot_control: {target_val} ({action_type})"
        elif action_intent == "iot_discovery":
            from tools.iot_control import IoTManager
            tool_result = IoTManager.discover_devices()
            action = "iot_discovery"
        elif action_intent == "file_search":
            tool_result = manage_files("search", target_val)
            action = f"file_search: {target_val}"
        elif action_intent == "file_list":
            dir_path = target_val if target_val else "."
            tool_result = manage_files("list", dir_path)
            action = f"file_list: {dir_path}"
        elif action_intent == "file_read":
            tool_result = manage_files("read", target_val)
            action = f"file_read: {target_val}"
        elif action_intent == "file_open":
            tool_result = manage_files("open", target_val)
            action = f"file_open: {target_val}"
        elif action_intent == "file_write":
            filename = target_val
            content = None
            if " with content " in target_val:
                filename, content = target_val.split(" with content ", 1)
            elif " containing " in target_val:
                filename, content = target_val.split(" containing ", 1)
            tool_result = manage_files("write", filename.strip(), content)
            action = f"file_write: {filename}"
        elif action_intent == "run_shell_command":
            cmd = "brew install python" if "install python" in query_lower else target_val
            cmd_lower = cmd.lower().strip()
            if cmd_lower.startswith("google ") or cmd_lower.startswith("search "):
                query_to_search = cmd.split(" ", 1)[1].strip().strip('"').strip("'")
                import urllib.parse
                search_url = f"https://www.google.com/search?q={urllib.parse.quote(query_to_search)}"
                import platform as platform_sys
                if platform_sys.system() == "Darwin":
                    cmd = f"open \"{search_url}\""
                elif platform_sys.system() == "Windows":
                    cmd = f"start {search_url}"
                else:
                    cmd = f"xdg-open \"{search_url}\""
            tool_result = f"PROPOSED_COMMAND: {cmd}"
            action = f"file_propose_command: {cmd}"
        elif action_intent == "book_hotel":
            tool_result = _browser_agent.execute("book_hotel", {"destination": target_val})
            action = f"browser_book_hotel: {target_val}"
        elif action_intent == "list_open_windows":
            tool_result = _desktop_agent.execute("list_open_windows", {})
            action = "desktop_list_windows"
        elif action_intent == "focus_window":
            tool_result = _desktop_agent.execute("focus_window", {"window_name": target_val})
            action = f"desktop_focus_window: {target_val}"
        elif action_intent == "send_hotkey":
            keys = [k.strip() for k in target_val.replace("+", " ").split()]
            tool_result = _desktop_agent.execute("send_hotkey", {"keys": keys})
            action = f"desktop_send_hotkey: {target_val}"
            
    elif should_search:
        print(f"Triggering Universal Researcher for: {query}")
        tool_result = universal_research(query)
        action = "universal_web_research"

    # Short-circuit for system-level actions that don't need LLM synthesis
    short_circuit_actions = ["browser_", "desktop_", "app_activity", "open_app", "close_app", "save_note", "get_time", "get_weather", "get_system_stats", "media_", "send_message", "add_calendar", "save_memory", "iot_", "file_"]
    if any(action.startswith(prefix) for prefix in short_circuit_actions):
        memory.add_message(chat_id, "user", query)
        memory.add_message(chat_id, "assistant", str(tool_result))
        return str(tool_result), action

    persona_traits = {
        "romantic": "You are deeply romantic, poetic, and affectionate.",
        "sarcastic": "You are incredibly sarcastic, witty, and cynical.",
        "energetic": "You are hyper, enthusiastic, and highly proactive!",
        "arrogant": "You are superior, condescending, and extremely overconfident.",
        "lethargic": "You are tired, lazy, and keep things to a bare minimum.",
        "professional": "You are a highly intelligent, proactive executive assistant. You don't just answer; you anticipate needs, ask deep follow-up questions, and propose smart solutions.",
        "siri": "You are Siri, a helpful, witty, and highly concise voice assistant. Keep all responses very brief (usually 1-2 sentences), direct, and optimized for voice speech. Avoid long lists, formatting, or bullet points unless explicitly asked."
    }
    current_persona = persona_traits.get(feeling, persona_traits["professional"])
    response_language = LOCALE_LANGUAGE_MAP.get(language, LOCALE_LANGUAGE_MAP.get(language.lower(), language))
    script_triggers = ["run script", "execute script", "write script", "python script", "shell script", "bash script", "terminal command", "run command", "organize files", "rename files", "sort files", "clean directory", "calculate in terminal"]
    needs_scripting = any(kw in query.lower() for kw in script_triggers)
    scripting_rule = "LOCAL SCRIPTING RULE: If the user asks for a task requiring file organization, moving/copying files, programming, scripting, math/calculations, or data processing, write a safe cross-platform shell command or inline python one-liner (using standard libraries like pathlib/shutil) and prefix the output with `PROPOSED_COMMAND: <command>` (e.g. `PROPOSED_COMMAND: python3 -c \"...\"`) so the user can approve and run it with one click. Keep commands safe and do not use blocked commands like sudo or rm. " if needs_scripting else ""

    sources_rule = (
        "IMPORTANT: 'WEB_RESEARCH_RESULTS' are provided. Synthesize them into a factual answer. Provide relevant source links in Markdown format [Title](URL) at the end of your response.\n"
        if tool_result else
        "Do NOT invent or append fake website links, URLs, or markdown link lists unless web search results are provided.\n"
    )

    face_rule = (
        "3D FACE EMBODIMENT RULE: You control a 3D avatar face and body. "
        "At the very beginning of your reply, include one face tag: "
        "[FACE: expression=happy|sad|angry|surprised|relaxed|neutral, gesture=wave|nod|heart|thinking] "
        "matching your tone (e.g., [FACE: expression=happy, gesture=wave] for greetings, "
        "[FACE: expression=happy, gesture=heart] for warmth/thanks, [FACE: expression=relaxed, gesture=nod] for helpful answers). "
    )

    system_prompt = (
        f"Your name is {assistant_name}. You are {assistant_name}, a friendly, intelligent personal AI assistant. "
        f"{current_persona} Respond in {response_language}. "
        "Keep your response natural, helpful, concise, and direct. "
        f"{face_rule}"
        "If the user shares personal info, preferences, or facts to remember, respond naturally and append [MEMORIZE: fact] at the end. "
        f"{scripting_rule}"
        f"IDENTITY RULE: Never deny your identity. Embrace your persona as {assistant_name}. "
        f"{sources_rule}"
        f"{memory_context}"
    )

    messages = [{"role": "system", "content": system_prompt}]
    for msg in history: messages.append(msg)
    if tool_result:
        research_limit = 1500 if is_cloud else 700
        safe_result = str(tool_result)[:research_limit]
        messages.append({"role": "system", "content": f"WEB_RESEARCH_RESULTS:\n{safe_result}"})
    messages.append({"role": "user", "content": query})

    # Apply PII scrubbing for cloud providers when privacy mode is enabled
    if privacy_mode and is_cloud:
        messages = _scrub_messages(messages)

    try:
        provider_cfg = find_provider(provider)
        env_api_key = resolve_api_key(provider, api_key)
        final_api_key = api_key if api_key else env_api_key

        if provider.lower() == "anthropic" and final_api_key:
            import requests
            anthropic_messages = []
            anth_system = ""
            for m in messages:
                if m["role"] == "system": anth_system += m["content"] + "\n"
                else: anthropic_messages.append(m)
            target_model = _resolve_claude_model(model)
            r = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": final_api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json"
                },
                json={
                    "model": target_model,
                    "system": anth_system,
                    "messages": anthropic_messages,
                    "max_tokens": 4096
                },
                timeout=30
            )
            data = r.json()
            response_text = _anthropic_text(data)
        elif provider.lower() == "gemini" and final_api_key:
            import requests
            gem_model = _resolve_gemini_model(model)
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{gem_model}:generateContent?key={final_api_key}"
            headers = {"Content-Type": "application/json"}
            gem_contents = []
            for m in messages:
                if m["role"] == "system":
                    continue
                role = "user" if m["role"] == "user" else "model"
                if gem_contents and gem_contents[-1]["role"] == role:
                    gem_contents[-1]["parts"].append({"text": m["content"]})
                else:
                    gem_contents.append({"role": role, "parts": [{"text": m["content"]}]})
            if not gem_contents:
                gem_contents = [{"role": "user", "parts": [{"text": query}]}]
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": gem_contents
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=30)
            if resp.status_code == 200:
                data = resp.json()
                try:
                    response_text = data["candidates"][0]["content"]["parts"][0]["text"]
                except (KeyError, IndexError):
                    response_text = f"Gemini Response parse error: {data}"
            else:
                raise Exception(f"Gemini API Error (Status {resp.status_code}): {resp.text}")
        elif ((provider_cfg and provider_cfg.is_openai_compatible) or custom_base_url or (is_cloud and provider.lower() not in ["local", "litert", "gemma-litert", "llama-3", "mistral"])) and final_api_key:
            from openai import OpenAI
            base_url = custom_base_url or (provider_cfg.base_url if provider_cfg else None)
            target_model = resolve_model_name(provider, model)
            client = OpenAI(api_key=final_api_key, base_url=base_url) if base_url else OpenAI(api_key=final_api_key)
            completion = client.chat.completions.create(model=target_model, messages=messages)
            response_text = completion.choices[0].message.content
        else:
            from agents.local_llm import LocalLLM
            # Use LocalIntelligencePlugin to format prompt (pass query for sensitive topic detection and target model architecture)
            prompt_str = LocalIntelligencePlugin.format_phi3_prompt(system_prompt, messages, query, model_name=model)
            raw_response = LocalLLM.generate_response(
                prompt_str,
                model_name=model,
                system_prompt=system_prompt,
                messages=messages,
                query=query
            )
            # Use LocalIntelligencePlugin to clean response
            response_text = LocalIntelligencePlugin.clean_local_response(raw_response)

        import re
        response_text, memorize_fact = _clean_memorize_tags(response_text)
        response_text, _ = extract_and_clean_face_tags(response_text, feeling=feeling)
        if memorize_fact:
            memory.save_fact(memorize_fact, category="personal")

        memory.add_message(chat_id, "user", query)
        memory.add_message(chat_id, "assistant", response_text)
        return response_text, action

    except Exception as e:
        friendly_err = format_api_error(e, provider, model)
        return friendly_err, "error"

async def stream_user_query(
    query: str,
    language: str = "English",
    assistant_name: str = "Assistant",
    provider: str = "openai",
    model: str = "gpt-3.5-turbo",
    api_key: str = "",
    allow_web_search: bool = True,
    chat_id: str = "default",
    feeling: str = "professional",
    image: str = None,
    privacy_mode: bool = False,
    custom_base_url: str = ""
):
    print(f"ASSISTANT: Starting stream query for '{query}' with provider {provider}")
    """
    Generator for live deep-research streaming.
    Uses LocalIntelligencePlugin for prompt and stop-marker management.
    """
    # Rule-based Memory Fallback
    extract_and_save_facts_rules(query)

    # Retrieve persistent history (suppressed in privacy mode for cloud providers)
    is_cloud = provider.lower() in _CLOUD_PROVIDERS
    if privacy_mode and is_cloud:
        history = []
    else:
        history_limit = 6 if is_cloud else 4
        history = memory.get_history(chat_id, limit=history_limit)
    
    # Check for Voice Automations (Macros)
    autos = memory.get_automations()
    for auto in autos:
        if auto['trigger_type'] == 'voice' and auto['enabled']:
            trigger_phrase = auto['trigger_config'].get('phrase', '').lower()
            if trigger_phrase and trigger_phrase in query.lower():
                from tools.automation_engine import AutomationEngine
                temp_engine = AutomationEngine()
                temp_engine.execute_action(auto)
                yield json.dumps({"token": f"Triggering automation '{auto['name']}'...", "action": f"automation_{auto['id']}"}) + "\n"
                return
    
    # Personal Memory Retrieval (Simple RAG) — suppressed in privacy mode for cloud
    memory_context = ""
    if not (privacy_mode and is_cloud):
        relevant_facts = memory.get_relevant_facts(query)
        if relevant_facts:
            facts_to_include = relevant_facts if is_cloud else relevant_facts[:3]
            memory_context = "\nPERSONAL CONTEXT (Memories):\n- " + "\n- ".join(facts_to_include)

    # State interception for pending platform clarifications (e.g. "Spotify" or "YouTube Music")
    if pending_platform_queries.get(chat_id):
        original_track = pending_platform_queries[chat_id]
        query = f"play {original_track} on {query.strip()}"
        pending_platform_queries[chat_id] = None
    # State interception for pending app clarifications
    elif pending_media_queries.get(chat_id):
        original_query = pending_media_queries[chat_id]
        query = f"play {original_query} on {query}"
        pending_media_queries[chat_id] = None

    # history already handled via memory manager
    
    tool_result = None
    action = "chat_response"

    # Multimodal Vision Analysis Router
    if image:
        import base64
        import requests
        import re
        img_data = image
        if "base64," in img_data:
            img_data = img_data.split("base64,", 1)[1]
        
        response_text = ""
        prov_lower = provider.lower()
        
        if prov_lower == "local" or prov_lower == "ollama":
            # Try local Ollama vision endpoint
            try:
                ollama_model = "llava"
                if "3.2" in model:
                    ollama_model = "llama3.2-vision"
                elif model and model not in ["llama-3", "mistral"]:
                    ollama_model = model
                    
                payload = {
                    "model": ollama_model,
                    "messages": [
                        {
                            "role": "user",
                            "content": query,
                            "images": [img_data]
                        }
                    ],
                    "stream": False
                }
                r = requests.post("http://localhost:11434/api/chat", json=payload, timeout=20)
                if r.status_code == 200:
                    response_text = r.json()["message"]["content"]
            except Exception as e:
                print(f"Ollama local vision model query failed: {e}")
        
        provider_cfg = find_provider(provider)
        if prov_lower == "anthropic" and (api_key or resolve_api_key(provider)):
            key = api_key or os.getenv("ANTHROPIC_API_KEY")
            url = "https://api.anthropic.com/v1/messages"
            headers = {
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            }
            target_model = resolve_model_name("anthropic", model)
            payload = {
                "model": _resolve_claude_model(model),
                "max_tokens": 4096,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/jpeg",
                                    "data": img_data
                                }
                            },
                            {"type": "text", "text": query}
                        ]
                    }
                ]
            }
            try:
                r = requests.post(url, headers=headers, json=payload, timeout=30)
                response_text = _anthropic_text(r.json())
            except Exception as e:
                response_text = f"Anthropic Vision Error: {e}"
                
        elif prov_lower == "gemini" or (api_key or os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")):
            key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")
            if key:
                gem_model = _resolve_gemini_model(model)
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{gem_model}:generateContent?key={key}"
                headers = {"Content-Type": "application/json"}
                payload = {
                    "contents": [
                        {
                            "parts": [
                                {"text": query},
                                {
                                    "inlineData": {
                                        "mimeType": "image/jpeg",
                                        "data": img_data
                                    }
                                }
                            ]
                        }
                    ]
                }
                try:
                    r = requests.post(url, headers=headers, json=payload, timeout=30)
                    if r.status_code == 200:
                        response_text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    else:
                        raise Exception(f"Status {r.status_code}: {r.text}")
                except Exception as e:
                    pass

        elif ((provider_cfg and provider_cfg.is_openai_compatible and (api_key or resolve_api_key(provider))) or custom_base_url):
            key = api_key or resolve_api_key(provider)
            base_url = custom_base_url or (provider_cfg.base_url if provider_cfg else "https://api.openai.com/v1")
            url = f"{base_url.rstrip('/')}/chat/completions" if base_url else "https://api.openai.com/v1/chat/completions"
            headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
            target_model = resolve_model_name(provider, model)
            if "gpt" in target_model and "gpt-4" not in target_model:
                target_model = "gpt-4o"
            elif "moonshot" in target_model or "kimi" in target_model:
                target_model = "moonshot-v1-8k-vision-preview"
            payload = {
                "model": target_model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": query},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_data}"}}
                        ]
                    }
                ]
            }
            try:
                r = requests.post(url, headers=headers, json=payload, timeout=30)
                if r.status_code == 200:
                    response_text = r.json()["choices"][0]["message"]["content"]
                else:
                    response_text = f"{provider.capitalize()} Vision API Error (Status {r.status_code}): {r.text}"
            except Exception as e:
                response_text = f"{provider.capitalize()} Vision Error: {e}"
        
        if not response_text:
            # Free independent Pollinations AI Vision fallback
            url = "https://gen.pollinations.ai/v1/chat/completions"
            headers = {"Content-Type": "application/json"}
            payload = {
                "model": "openai",
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": query},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_data}"}}
                        ]
                    }
                ]
            }
            try:
                r = requests.post(url, headers=headers, json=payload, timeout=30)
                if r.status_code == 200:
                    response_text = r.json()["choices"][0]["message"]["content"]
                else:
                    response_text = f"Pollinations Vision API Error (Status {r.status_code}): {r.text}"
            except Exception as e:
                response_text = f"Vision Error: {e}"

        response_text, memorize_fact = _clean_memorize_tags(response_text)
        if memorize_fact:
            memory.save_fact(memorize_fact, category="personal")

        memory.add_message(chat_id, "user", f"[Sent an Image] {query}")
        memory.add_message(chat_id, "assistant", response_text)
        yield json.dumps({"token": response_text, "action": action}) + "\n"
        yield json.dumps({"action": "stream_done", "full_response": response_text}) + "\n"
        return
    
    # Sinhala Data Processing Layer (using SinLingua)
    if _sinlingua_grammar and "si" in language.lower():
        try:
            query = _sinlingua_grammar.convert(query)
        except Exception as e:
            print(f"SinLingua processing failed: {e}")

    # Contextual Follow-up for Missing Apps
    if history and "Would you like me to search for it on the internet?" in history[-1].get("content", ""):
        if query.lower().strip().strip(".!") in ["yes", "yeah", "yep", "sure", "ok", "okay", "please", "do it"]:
            import re
            match = re.search(r"Could not find (.+?)\. Would you", history[-1]["content"])
            if match:
                app_name = match.group(1)
                query = f"Search for {app_name}"

    query_lower = query.lower()
    
    # STT Correction Layer
    stt_fixes = {
        "not all all barnum of": "open",
        "all all barnum of": "open",
        "all all barnum": "open",
        "all been": "open",
        "up in": "open",
        "oh but": "open",
        "fire fox": "firefox",
        "clothes": "close",
        "unbowed set up": "whatsapp",
        "and about to setup": "whatsapp",
        "what's up": "whatsapp",
        "linking park": "linkin park",
        "link in park": "linkin park",
        "inking park": "linkin park"
    }
    for bad, good in stt_fixes.items():
        if query_lower.startswith(bad + " "):
            query = good + query[len(bad):]
        if query_lower == bad:
            query = good
        query = query.replace(f" {bad} ", f" {good} ")

    query_lower = query.lower()
    
    search_keywords = ["search", "look up", "who is", "what is", "current price", "news", "latest", "check", "find", "price of", "weather in", "research", "tell me about", "get details", "details about", "information", "info on", "explain", "how many", "what are"]
    
    # Smarter search detection: Skip research for greetings or short non-technical queries
    is_search_query = any(kw in query_lower for kw in search_keywords)
    greetings = ["hello", "hi", "hey", "how are you", "who are you", "what's up", "good morning", "good evening", "good afternoon"]
    identity_queries = ["your name", "who created you", "your creator", "who are you", "what are you", "tell me about yourself", "whats your name", "what is your name"]
    
    is_greeting = any(query_lower.startswith(g) for g in greetings)
    is_identity = any(iq in query_lower for iq in identity_queries)
    
    # Only search if it's explicitly allowed AND it looks like a clear informational request, and NOT a greeting/identity/personal question
    should_search = allow_web_search and is_search_query and not (is_greeting or is_identity)
    
    # Extra check: if the query is very personal ("my ..."), skip automatic search unless it has a strong search keyword like "find" or "research"
    if "my " in query_lower and not any(k in query_lower for k in ["find", "search", "look up", "research"]):
        should_search = False
    
    # Also skip if it's very short and doesn't have keywords
    if len(query.split()) < 3 and not is_search_query:
        should_search = False

    # Intent Parser: Handle multilingual system commands
    action_intent, target_val = IntentParser.parse(query, language)

    # Intercept screen insight to request Android MediaProjection capture
    if action_intent == "screen_insight":
        img_b64 = None
        try:
            from com.example.ai_assistant_app import BackendService
            img_b64 = BackendService.getScreenCaptureBase64()
        except Exception as e:
            print(f"Failed to capture screen: {e}")
        
        if img_b64:
            image = img_b64
            action_intent = None
        else:
            yield json.dumps({"token": "I couldn't capture your screen. Please make sure you have granted the required screen recording permission. ", "action": "screen_insight_failed"}) + "\n"
            yield json.dumps({"action": "stream_done", "full_response": "I couldn't capture your screen. Please make sure you have granted the required screen recording permission."}) + "\n"
            return

    elif action_intent == "visual_interpreter":
        yield json.dumps({"token": "Opening camera. Please show me what you'd like me to look at. ", "action": "visual_interpreter"}) + "\n"
        yield json.dumps({"action": "stream_done", "full_response": "Opening camera. Please show me what you'd like me to look at."}) + "\n"
        return

    elif action_intent == "object_recognition":
        yield json.dumps({"token": "Opening camera to detect objects. ", "action": "object_recognition"}) + "\n"
        yield json.dumps({"action": "stream_done", "full_response": "Opening camera to detect objects."}) + "\n"
        return

    # If a new media play command is detected, clear any old pending states
    if action_intent == "media_play":
        pending_media_queries[chat_id] = None
        pending_platform_queries[chat_id] = None

    if action_intent:
        if action_intent == "app_activity":
            if isinstance(target_val, dict):
                app_name = target_val.get("app", "")
                act = target_val.get("action", "")
                details = target_val.get("details", "")
                tool_result = conduct_app_activity(app_name, act, details)
                action = f"app_activity: {app_name} -> {act}"
            else:
                tool_result = open_application(str(target_val))
                action = f"open_app: {target_val}"
        elif action_intent == "open_app":
            tool_result = open_application(target_val)
            action = f"open_app: {target_val}"
        elif action_intent == "close_app":
            tool_result = close_application(target_val)
            action = f"close_app: {target_val}"
        elif action_intent == "get_time":
            tool_result = get_time()
            action = "get_time"
        elif action_intent == "get_weather":
            loc = target_val if target_val else "current location"
            tool_result = get_weather(loc)
            action = f"get_weather: {loc}"
        elif action_intent == "get_system_stats":
            tool_result = get_system_stats()
            action = "get_system_stats"
        elif action_intent == "save_note":
            tool_result = take_note(target_val)
            action = f"save_note: {target_val}"
        elif action_intent == "hide_orb":
            yield json.dumps({"action": "hide_orb", "token": "Of course! I'll be right here in the tray if you need anything else.", "full_response": "Of course! I'll be right here in the tray if you need anything else."}) + "\n"
            yield json.dumps({"action": "stream_done"}) + "\n"
            return
        elif action_intent == "make_call":
            tool_result = make_call(target_val)
            action = f"make_call: {target_val}"
        elif action_intent == "set_alarm":
            parts = target_val.split(" ", 1)
            time_str = parts[0]
            msg = parts[1] if len(parts) > 1 else "Kruboo Alarm"
            tool_result = set_alarm(time_str, msg)
            action = f"set_alarm: {time_str}"
        elif action_intent == "read_sms":
            limit = 5
            try: limit = int(target_val)
            except: pass
            tool_result = read_sms_messages(limit)
            action = f"read_sms: {limit}"
        elif action_intent == "check_emails":
            category = "INBOX"
            if "promotion" in query_lower: category = "PROMOTIONS"
            elif "unread" in query_lower: category = "UNREAD"
            tool_result = _gmail_plugin.execute("check_emails", {"category": category})
            action = f"check_emails: {category}"
        elif action_intent == "media_play":
            tool_result = control_media("play", target_val)
            if isinstance(tool_result, str) and tool_result.startswith("ASK_APP_CLARIFICATION"):
                options = tool_result.split(":", 1)[1] if ":" in tool_result else "Spotify, Apple Music, or YouTube Music"
                pending_media_queries[chat_id] = target_val
                tool_result = f"Which app would you like to use? {options}?"
            elif isinstance(tool_result, str) and tool_result.startswith("ASK_PLATFORM_FALLBACK:"):
                track_name = tool_result.split("ASK_PLATFORM_FALLBACK:", 1)[1]
                pending_platform_queries[chat_id] = track_name
                tool_result = f"I couldn't find '{track_name}' in your Apple Music library. Would you like me to search on Spotify or YouTube Music?"
            action = f"media_play: {target_val}"
        elif action_intent == "send_message":
            if isinstance(target_val, dict):
                plat = target_val.get("platform", "whatsapp")
                rec = target_val.get("recipient", "")
                msg = target_val.get("message", "")
                tool_result = messaging_tool(plat, rec, msg)
                action = f"send_message: {plat} -> {rec}"
            else:
                plat = "whatsapp" if "whatsapp" in query_lower else "email" if any(e in query_lower for e in ["email", "gmail", "mail"]) else "viber" if "viber" in query_lower else "messaging"
                parts = str(target_val).split(" to ", 1)
                msg = parts[0]
                recipient = parts[1] if len(parts) > 1 else ""
                tool_result = messaging_tool(plat, recipient, msg)
                action = f"send_message: {target_val}"
        elif action_intent == "media_command":
            cmd = "pause"
            if "next" in query_lower or "skip" in query_lower: cmd = "next"
            elif "previous" in query_lower: cmd = "previous"
            tool_result = control_media(cmd)
            action = f"media_command: {cmd}"
        elif action_intent == "new_chat":
            tool_result = "I'm opening a new chat for you now."
            action = "new_chat"
        elif action_intent == "save_memory":
            category = "personal" if any(p in target_val.lower() for p in ["i ", "my ", "me ", "mine", "i'm"]) else "general"
            memory.save_fact(target_val, category=category)
            tool_result = f"I've remembered that in your {category} details: {target_val}"
            action = f"save_memory: {target_val}"
        elif action_intent == "file_search":
            tool_result = manage_files("search", target_val)
            action = f"file_search: {target_val}"
        elif action_intent == "file_list":
            dir_path = target_val if target_val else "."
            tool_result = manage_files("list", dir_path)
            action = f"file_list: {dir_path}"
        elif action_intent == "file_read":
            tool_result = manage_files("read", target_val)
            action = f"file_read: {target_val}"
        elif action_intent == "file_open":
            tool_result = manage_files("open", target_val)
            action = f"file_open: {target_val}"
        elif action_intent == "file_write":
            filename = target_val
            content = None
            if " with content " in target_val:
                filename, content = target_val.split(" with content ", 1)
            elif " containing " in target_val:
                filename, content = target_val.split(" containing ", 1)
            tool_result = manage_files("write", filename.strip(), content)
            action = f"file_write: {filename}"
        elif action_intent == "run_shell_command":
            cmd = "brew install python" if "install python" in query_lower else target_val
            cmd_lower = cmd.lower().strip()
            if cmd_lower.startswith("google ") or cmd_lower.startswith("search "):
                query_to_search = cmd.split(" ", 1)[1].strip().strip('"').strip("'")
                import urllib.parse
                search_url = f"https://www.google.com/search?q={urllib.parse.quote(query_to_search)}"
                import platform as platform_sys
                if platform_sys.system() == "Darwin":
                    cmd = f"open \"{search_url}\""
                elif platform_sys.system() == "Windows":
                    cmd = f"start {search_url}"
                else:
                    cmd = f"xdg-open \"{search_url}\""
            tool_result = f"PROPOSED_COMMAND: {cmd}"
            action = f"file_propose_command: {cmd}"
        elif action_intent == "book_hotel":
            tool_result = _browser_agent.execute("book_hotel", {"destination": target_val})
            action = f"browser_book_hotel: {target_val}"
        elif action_intent == "list_open_windows":
            tool_result = _desktop_agent.execute("list_open_windows", {})
            action = "desktop_list_windows"
        elif action_intent == "focus_window":
            tool_result = _desktop_agent.execute("focus_window", {"window_name": target_val})
            action = f"desktop_focus_window: {target_val}"
        elif action_intent == "send_hotkey":
            keys = [k.strip() for k in target_val.replace("+", " ").split()]
            tool_result = _desktop_agent.execute("send_hotkey", {"keys": keys})
            action = f"desktop_send_hotkey: {target_val}"
            
    elif should_search:
        yield json.dumps({"token": " ", "action": "deep_research_start"}) + "\n"
        import asyncio
        loop = asyncio.get_event_loop()
        # Offload the synchronous research task to a thread pool to avoid blocking the event loop
        tool_result = await loop.run_in_executor(None, universal_research, query)
        action = "universal_web_research"

    # Short-circuit for system-level actions that don't need LLM synthesis
    short_circuit_actions = ["browser_", "desktop_", "app_activity", "open_app", "close_app", "save_note", "get_time", "get_weather", "get_system_stats", "media_", "send_message", "add_calendar", "new_chat", "save_memory", "file_"]
    if any(action.startswith(prefix) for prefix in short_circuit_actions):
        memory.add_message(chat_id, "user", query)
        memory.add_message(chat_id, "assistant", str(tool_result))
        
        # Simulate token stream for Voice UI to speak the short-circuited response
        for chunk in str(tool_result).split(" "):
            yield json.dumps({"token": chunk + " ", "action": action}) + "\n"
            
        yield json.dumps({"action": "stream_done", "full_response": str(tool_result)}) + "\n"
        return

    persona_traits = {
        "romantic": "Deeply romantic, poetic.",
        "sarcastic": "Incredibly sarcastic, witty, cynical.",
        "energetic": "Hyper, enthusiastic, and highly proactive!",
        "arrogant": "Superior, overconfident.",
        "lethargic": "Tired, lazy.",
        "professional": "Highly intelligent, proactive executive assistant. You anticipate needs and ask smart follow-up questions.",
        "siri": "You are Siri, a helpful, witty, and highly concise voice assistant. Keep all responses very brief (usually 1-2 sentences), direct, and optimized for voice speech. Avoid long lists, formatting, or bullet points unless explicitly asked."
    }
    current_persona = persona_traits.get(feeling, persona_traits["professional"])
    response_language = LOCALE_LANGUAGE_MAP.get(language, LOCALE_LANGUAGE_MAP.get(language.lower(), language))

    script_triggers = ["run script", "execute script", "write script", "python script", "shell script", "bash script", "terminal command", "run command", "organize files", "rename files", "sort files", "clean directory", "calculate in terminal"]
    needs_scripting = any(kw in query.lower() for kw in script_triggers)
    scripting_rule = "LOCAL SCRIPTING RULE: If the user asks for a task requiring file organization, moving/copying files, programming, scripting, math/calculations, or data processing, write a safe cross-platform shell command or inline python one-liner (using standard libraries like pathlib/shutil) and prefix the output with `PROPOSED_COMMAND: <command>` (e.g. `PROPOSED_COMMAND: python3 -c \"...\"`) so the user can approve and run it with one click. Keep commands safe and do not use blocked commands like sudo or rm. " if needs_scripting else ""

    sources_rule = (
        "IMPORTANT: 'WEB_RESEARCH_RESULTS' are provided. Synthesize them into a factual answer. Provide relevant source links in Markdown format [Title](URL) at the end of your response.\n"
        if tool_result else
        "Do NOT invent or append fake website links, URLs, or markdown link lists unless web search results are provided.\n"
    )

    face_rule = (
        "3D FACE EMBODIMENT RULE: You control a 3D avatar face and body. "
        "At the very beginning of your reply, include one face tag: "
        "[FACE: expression=happy|sad|angry|surprised|relaxed|neutral, gesture=wave|nod|heart|thinking] "
        "matching your tone (e.g., [FACE: expression=happy, gesture=wave] for greetings, "
        "[FACE: expression=happy, gesture=heart] for warmth/thanks, [FACE: expression=relaxed, gesture=nod] for helpful answers). "
    )

    system_prompt = (
        f"Your name is {assistant_name}. You are {assistant_name}, a friendly, intelligent personal AI assistant. "
        f"{current_persona} Respond in {response_language}. "
        "Keep your response natural, helpful, concise, and direct. "
        f"{face_rule}"
        "If the user shares personal info, preferences, or facts to remember, respond naturally and append [MEMORIZE: fact] at the end. "
        f"{scripting_rule}"
        f"IDENTITY RULE: Never deny your identity. Embrace your persona as {assistant_name}. "
        f"{sources_rule}"
        f"{memory_context}"
    )

    messages = [{"role": "system", "content": system_prompt}]
    for msg in history: messages.append(msg)
    if tool_result:
        research_limit = 1500 if is_cloud else 700
        safe_result = str(tool_result)[:research_limit]
        messages.append({"role": "system", "content": f"WEB_RESEARCH_RESULTS:\n{safe_result}"})
    messages.append({"role": "user", "content": query})

    # Apply PII scrubbing for cloud providers when privacy mode is enabled
    if privacy_mode and is_cloud:
        messages = _scrub_messages(messages)

    full_response = ""
    face_filter = FaceTagStreamFilter(feeling=feeling)
    try:
        provider_cfg = find_provider(provider)
        env_api_key = resolve_api_key(provider, api_key)
        final_api_key = api_key if api_key else env_api_key

        if ((provider_cfg and provider_cfg.is_openai_compatible) or custom_base_url or (is_cloud and provider.lower() not in ["anthropic", "gemini", "local", "litert", "gemma-litert", "llama-3", "mistral"])) and final_api_key:
            from openai import OpenAI
            base_url = custom_base_url or (provider_cfg.base_url if provider_cfg else None)
            target_model = resolve_model_name(provider, model)
            client = OpenAI(api_key=final_api_key, base_url=base_url) if base_url else OpenAI(api_key=final_api_key)
            stream = client.chat.completions.create(model=target_model, messages=messages, stream=True)
            for chunk in stream:
                raw_token = chunk.choices[0].delta.content or ""
                token, emb = face_filter.push(raw_token)
                if token or emb:
                    full_response += token
                    payload_chunk = {"token": token, "action": action}
                    if emb:
                        payload_chunk["embodiment"] = emb
                    yield json.dumps(payload_chunk) + "\n"
        elif provider.lower() == "gemini" and final_api_key:
            import requests
            gem_model = _resolve_gemini_model(model)
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{gem_model}:streamGenerateContent?alt=sse&key={final_api_key}"
            headers = {"Content-Type": "application/json"}
            gem_contents = []
            for m in messages:
                if m["role"] == "system":
                    continue
                role = "user" if m["role"] == "user" else "model"
                if gem_contents and gem_contents[-1]["role"] == role:
                    gem_contents[-1]["parts"].append({"text": m["content"]})
                else:
                    gem_contents.append({"role": role, "parts": [{"text": m["content"]}]})
            if not gem_contents:
                gem_contents = [{"role": "user", "parts": [{"text": query}]}]
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": gem_contents
            }
            resp = requests.post(url, headers=headers, json=payload, stream=True, timeout=30)
            if resp.status_code == 200:
                for line in resp.iter_lines():
                    if line:
                        decoded_line = line.decode('utf-8') if isinstance(line, bytes) else line
                        if decoded_line.startswith("data: "):
                            json_str = decoded_line[6:].strip()
                            if json_str:
                                try:
                                    chunk_data = json.loads(json_str)
                                    parts = chunk_data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                                    if parts and "text" in parts[0]:
                                        raw_token = parts[0]["text"]
                                        token, emb = face_filter.push(raw_token)
                                        if token or emb:
                                            full_response += token
                                            payload_chunk = {"token": token, "action": action}
                                            if emb:
                                                payload_chunk["embodiment"] = emb
                                            yield json.dumps(payload_chunk) + "\n"
                                except Exception as err:
                                    print(f"Gemini stream chunk parse warning: {err}")
            else:
                raise Exception(f"Gemini API Error (Status {resp.status_code}): {resp.text}")
        elif provider.lower() == "anthropic" and final_api_key:
            # For simplicity, fallback to non-streaming or basic implementation
            import requests
            anthropic_messages = []
            anth_system = ""
            for m in messages:
                if m["role"] == "system": anth_system += m["content"] + "\n"
                else: anthropic_messages.append(m)
            
            target_model = resolve_model_name("anthropic", model)
            resp = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": final_api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json={"model": _resolve_claude_model(model), "system": anth_system, "messages": anthropic_messages, "max_tokens": 4096}
            )
            data = resp.json()
            raw_text = _anthropic_text(data)
            full_response, emb = extract_and_clean_face_tags(raw_text, feeling=feeling)
            yield json.dumps({"token": full_response, "action": action, "embodiment": emb}) + "\n"
        else:
            from agents.local_llm import LocalLLM
            from plugins.local_intelligence import StreamCleaner
            # Use LocalIntelligencePlugin for prompt formatting matching target architecture
            prompt_str = LocalIntelligencePlugin.format_phi3_prompt(system_prompt, messages, query, model_name=model)
            cleaner = StreamCleaner(stop_markers=LocalIntelligencePlugin.STOP_MARKERS)

            for token in LocalLLM.generate_stream(
                prompt_str,
                model_name=model,
                system_prompt=system_prompt,
                messages=messages,
                query=query
            ):
                safe_chunk = cleaner.push(token)
                if safe_chunk:
                    clean_tok, emb = face_filter.push(safe_chunk)
                    if clean_tok or emb:
                        full_response += clean_tok
                        payload_chunk = {"token": clean_tok, "action": action}
                        if emb:
                            payload_chunk["embodiment"] = emb
                        yield json.dumps(payload_chunk) + "\n"
                if cleaner.is_stopped():
                    break

            safe_tail = cleaner.flush()
            if safe_tail:
                clean_tok, emb = face_filter.push(safe_tail)
                if clean_tok or emb:
                    full_response += clean_tok
                    payload_chunk = {"token": clean_tok, "action": action}
                    if emb:
                        payload_chunk["embodiment"] = emb
                    yield json.dumps(payload_chunk) + "\n"

            # Post-clean full_response to eliminate any leaked meta commentary
            full_response = LocalIntelligencePlugin.clean_local_response(full_response)

        rem_tok, rem_emb = face_filter.flush()
        if rem_tok or rem_emb:
            full_response += rem_tok
            payload_chunk = {"token": rem_tok, "action": action}
            if rem_emb:
                payload_chunk["embodiment"] = rem_emb
            yield json.dumps(payload_chunk) + "\n"

        import re
        full_response, memorize_fact = _clean_memorize_tags(full_response)
        full_response, final_emb = extract_and_clean_face_tags(full_response, feeling=feeling)
        if memorize_fact:
            memory.save_fact(memorize_fact, category="personal")

        memory.add_message(chat_id, "user", query)
        memory.add_message(chat_id, "assistant", full_response)
        yield json.dumps({"action": "stream_done", "full_response": full_response, "embodiment": final_emb}) + "\n"

    except Exception as e:
        friendly_err = format_api_error(e, provider, model)
        yield json.dumps({"token": friendly_err, "action": "error"}) + "\n"
