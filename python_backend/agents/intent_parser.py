import json
import os

class IntentParser:
    _intents = {}

    @classmethod
    def load_intents(cls, language: str):
        # Cache the intents so we don't read disk on every query
        if language in cls._intents:
            return cls._intents[language]

        # Use full module path
        base_dir = os.path.dirname(os.path.dirname(__file__))
        
        # Default to English if language string is malformed
        lang_code = "en"
        if "si" in language.lower():
            lang_code = "si"
            
        file_path = os.path.join(base_dir, "locales", f"intents_{lang_code}.json")
        
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                intents = json.load(f)
                cls._intents[language] = intents
                return intents
        except Exception as e:
            print(f"Failed to load intent file: {file_path}. Error: {e}")
            # Fallback to empty mappings
            return {}

    @classmethod
    def parse(cls, query: str, language: str = "en-US") -> tuple[str, str]:
        """
        Parses a query and returns a tuple of (action_name, target_value)
        Returns (None, None) if no matching system intent is found.
        """
        query_lower = query.lower()
        
        # STT Correction Layer (Handles Vosk mis-transcriptions for common English commands)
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
            "about sub": "whatsapp",
            "about set up": "whatsapp",
            "about setup": "whatsapp",
            "what's up": "whatsapp",
            "me she": "nish",
            "nishi": "nish",
            "kruboo": "kruubu",
            "kru bu": "kruubu",
            "bookings.com": "booking.com",
            "bookings": "booking"
        }
        for bad, good in stt_fixes.items():
            query_lower = query_lower.replace(bad, good)
            
        # Conversational Prefix & Wake Word Stripping
        import re
        prefix_pattern = r'^(?:(?:hey|hi|hello|ok|okay)?\s*(?:kruboo|kruubu|siri|assistant)?\s*[,:]?\s*(?:can you (?:please )?|could you (?:please )?|please |will you |would you |can (?:kruboo|kruubu) (?:please )?|(?:kruboo|kruubu) (?:please )?|now |then |also |and now |and then |just |so )+)+'
        query_lower = re.sub(prefix_pattern, '', query_lower, flags=re.IGNORECASE).strip()
            
        intents = cls.load_intents(language)
        
        # ── 1. Compound App Activity Recognition ──
        # Dynamically pulls all installed applications from the local computer + common service aliases
        from tools.app_discovery import AppDiscoveryEngine
        dynamic_installed = set(AppDiscoveryEngine.get_app_names())
        base_apps = {
            "spotify", "youtube", "chrome", "google chrome", "firefox", "safari", "maps", 
            "google maps", "google", "notes", "apple notes", "calculator", "antigravity", 
            "cursor", "vscode", "terminal", "vlc", "apple music", "youtube music", 
            "calendar", "mail", "gmail", "whatsapp", "telegram", "slack", "notion", "browser"
        }
        KNOWN_APPS = base_apps.union(dynamic_installed)

        compound_pat1 = re.compile(
            r'^(?:open|launch|start|run)\s+(?P<app>[a-zA-Z0-9\s._-]+?)\s+(?:and|to|then)\s+(?P<action>play|search|find|write|type|calculate|compute|send|message|call|navigate|watch|listen to|look up|go to|create|open|start|build|init|initialize)\s+(?P<details>.+)$',
            re.IGNORECASE
        )
        m1 = compound_pat1.match(query_lower)
        if m1:
            app = m1.group("app").strip()
            if len(app) < 25 and not any(p in app for p in [".", ",", "?", "!"]) and (" and " not in app):
                return "app_activity", {
                    "app": app,
                    "action": m1.group("action").strip(),
                    "details": m1.group("details").strip()
                }

        # e.g., "search in safari for hotels in colombo", "search on chrome for flights", "look up in google maps for restaurants"
        compound_pat3 = re.compile(
            r'^(?P<action>search|find|look up|look for|check|browse)\s+(?:in|on|using|with|via)\s+(?P<app>[a-zA-Z0-9\s._-]+?)\s+(?:for\s+|about\s+)?(?P<details>.+)$',
            re.IGNORECASE
        )
        m3 = compound_pat3.match(query_lower)
        if m3:
            app = m3.group("app").strip()
            if app.lower() in KNOWN_APPS or app.lower().endswith(("app", "application", "browser")):
                return "app_activity", {
                    "app": app,
                    "action": m3.group("action").strip(),
                    "details": m3.group("details").strip()
                }

        # e.g., "search safari for hotels in colombo", "search youtube for lo-fi beats", "search spotify for coldplay"
        compound_pat4 = re.compile(
            r'^(?P<action>search|find|look up|browse)\s+(?P<app>safari|chrome|google chrome|firefox|edge|brave|browser|google|youtube|spotify|maps|google maps|notes|apple notes)\s+(?:for\s+|about\s+)?(?P<details>.+)$',
            re.IGNORECASE
        )
        m4 = compound_pat4.match(query_lower)
        if m4:
            return "app_activity", {
                "app": m4.group("app").strip(),
                "action": m4.group("action").strip(),
                "details": m4.group("details").strip()
            }

        # e.g., "play starboy on spotify", "search recipes on chrome", "search hotels in colombo on safari"
        compound_pat2 = re.compile(
            r'^(?P<action>play|listen to|watch|search for|search|find|look up|write|type|navigate to|start|create|build)\s+(?P<details>.+)\s+(?P<prep>on|in|using|with|via)\s+(?P<app>[a-zA-Z0-9\s._-]+)$',
            re.IGNORECASE
        )
        m2 = compound_pat2.match(query_lower)
        if m2:
            app = m2.group("app").strip()
            prep = m2.group("prep").strip().lower()
            if len(app) < 25 and not any(p in app for p in [".", ",", "?", "!"]) and (" and " not in app):
                if prep == "in":
                    if app.lower() in KNOWN_APPS or app.lower().endswith(("app", "application", "browser")):
                        return "app_activity", {
                            "app": app,
                            "action": m2.group("action").strip(),
                            "details": m2.group("details").strip()
                        }
                else:
                    return "app_activity", {
                        "app": app,
                        "action": m2.group("action").strip(),
                        "details": m2.group("details").strip()
                    }

        # ── 2. Specialized Web & Hotel Booking Automation ──
        pat_hotel = re.compile(
            r'.*?(?:book|find|search for|look for)(?: a)? hotels?\s+(?:in|at|near)\s+(?P<dest>[a-zA-Z0-9\s._-]+?)(?: on booking(?:\.com)?)?$',
            re.IGNORECASE
        )
        m_hotel = pat_hotel.match(query_lower)
        if m_hotel:
            return "book_hotel", m_hotel.group("dest").strip()

        # e.g., "google hotels in colombo", "search the web for apple stock", "search google for..."
        web_search_pat = re.compile(
            r'^(?:google|search google for|search the web for|search online for|web search for|search web for)\s+(?P<query>.+)$',
            re.IGNORECASE
        )
        m_web = web_search_pat.match(query_lower)
        if m_web:
            return "app_activity", {
                "app": "browser",
                "action": "search",
                "details": m_web.group("query").strip()
            }

        # ── 3. Specialized Messaging Recognition ──
        # e.g., "send a whatsapp message to Nish saying i love you", "send message to Nish on whatsapp saying hello"
        msg_pat2 = re.compile(
            r'^(?:send\s+(?:a\s+)?(?:text\s+|sms\s+)?message\s+to\s+(?P<recipient>[a-zA-Z0-9\s._@+-]+?)\s+(?:on|via|using)\s+(?P<platform>whatsapp|viber|telegram|slack|imessage|signal|email|gmail|sms)\s+(?:saying|that|with message|with text|:)?\s*(?P<message>.+)$)',
            re.IGNORECASE
        )
        m_msg2 = msg_pat2.match(query_lower)
        if m_msg2:
            plat = m_msg2.group("platform").strip().lower()
            if plat in ["sms"]: plat = "whatsapp"
            return "send_message", {
                "platform": plat,
                "recipient": m_msg2.group("recipient").strip(),
                "message": m_msg2.group("message").strip()
            }

        msg_pat1 = re.compile(
            r'^(?:send\s+(?:an?\s+)?)?(?P<platform>whatsapp|viber|telegram|slack|imessage|signal|email|gmail|mail|sms|text|message)(?:\s+message)?\s+to\s+(?P<recipient>[a-zA-Z0-9\s._@+-]+?)\s+(?:saying|that|with message|with text|:)\s*(?P<message>.+)$',
            re.IGNORECASE
        )
        m_msg1 = msg_pat1.match(query_lower)
        if m_msg1:
            plat = m_msg1.group("platform").strip().lower()
            if plat in ["text", "sms", "message"]:
                plat = "whatsapp"
            return "send_message", {
                "platform": plat,
                "recipient": m_msg1.group("recipient").strip(),
                "message": m_msg1.group("message").strip()
            }

        msg_pat3 = re.compile(
            r'^(?:send\s+(?:an?\s+)?)?(?P<platform>whatsapp|viber|telegram|slack|imessage|signal|email|gmail)\s+(?P<recipient>[a-zA-Z0-9\s._@+-]+?)\s+(?:saying|that|:)\s*(?P<message>.+)$',
            re.IGNORECASE
        )
        m_msg3 = msg_pat3.match(query_lower)
        if m_msg3:
            return "send_message", {
                "platform": m_msg3.group("platform").strip().lower(),
                "recipient": m_msg3.group("recipient").strip(),
                "message": m_msg3.group("message").strip()
            }

        # ── 4. Desktop Automation Commands ──
        if query_lower in ["list open windows", "show open windows", "show active applications", "list active windows", "what apps are open"]:
            return "list_open_windows", ""

        pat_focus = re.compile(r'^(?:focus window|switch to window|switch to app|bring to front)\s+(?P<win>.+)$', re.IGNORECASE)
        m_focus = pat_focus.match(query_lower)
        if m_focus:
            return "focus_window", m_focus.group("win").strip()

        pat_hotkey = re.compile(r'^(?:press hotkey|send shortcut|press key|press keys)\s+(?P<keys>.+)$', re.IGNORECASE)
        m_hotkey = pat_hotkey.match(query_lower)
        if m_hotkey:
            return "send_hotkey", m_hotkey.group("keys").strip()

        # ── 2. Direct URL/Domain Recognition ──
        # If the query looks like a domain name, auto-trigger open_app
        url_pattern = r'^([a-zA-Z0-9-]+\.)+(com|net|org|io|gov|lk|me|dev|ai|app)(\/[^\s]*)?$'
        if re.match(url_pattern, query_lower):
            return "open_app", query_lower

        for action, trigger_phrases in intents.items():
            for phrase in trigger_phrases:
                if phrase in query_lower:
                    # Logic for extracting target value based on where the phrase is
                    if query_lower.startswith(phrase):
                        target = query_lower.replace(phrase, "", 1).strip()
                    else:
                        # If the phrase is in the middle, assume the target follows the phrase
                        target = query_lower.split(phrase, 1)[1].strip()
                    
                    # For specific intents that don't always need a target, return action
                    if action in ["hide_orb", "get_time"] and not target:
                        return action, ""
                    if action == "get_weather" and (not target or target == "today"):
                        target = "current location"
                        
                    return action, target
                    
        return None, None
