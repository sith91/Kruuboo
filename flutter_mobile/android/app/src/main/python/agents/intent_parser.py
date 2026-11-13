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
            "what's up": "whatsapp",
            "kruboo": "kruubu",
            "kru bu": "kruubu",
            "bookings.com": "booking.com",
            "bookings": "booking"
        }
        for bad, good in stt_fixes.items():
            query_lower = query_lower.replace(bad, good)
            
        # Conversational Prefix & Wake Word Stripping
        import re
        prefix_pattern = r'^(?:can you (?:please )?|could you (?:please )?|please |can (?:kruboo|kruubu) (?:please )?|(?:kruboo|kruubu) (?:please )?)'
        query_lower = re.sub(prefix_pattern, '', query_lower, flags=re.IGNORECASE).strip()
            
        intents = cls.load_intents(language)
        
        # ── 1. Compound App Activity Recognition ──
        KNOWN_APPS = {
            "spotify", "youtube", "chrome", "google chrome", "firefox", "safari", "maps", 
            "google maps", "google", "notes", "apple notes", "calculator", "antigravity", 
            "cursor", "vscode", "terminal", "vlc", "apple music", "youtube music", 
            "calendar", "mail", "gmail", "whatsapp", "telegram", "slack", "notion"
        }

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

        # ── 2. Specialized Web & Hotel Booking Automation ──
        pat_hotel = re.compile(
            r'.*?(?:book|find|search for|look for)(?: a)? hotel (?:in|at|near) (?P<dest>[a-zA-Z0-9\s._-]+?)(?: on booking(?:\.com)?)?$',
            re.IGNORECASE
        )
        m_hotel = pat_hotel.match(query_lower)
        if m_hotel:
            return "book_hotel", m_hotel.group("dest").strip()

        # e.g., "play starboy on spotify", "search recipes on chrome", "write todo in notes"
        compound_pat2 = re.compile(
            r'^(?P<action>play|listen to|watch|search|find|look up|write|type|navigate to|start|create|build)\s+(?P<details>.+?)\s+(?P<prep>on|in|using|with|via)\s+(?P<app>[a-zA-Z0-9\s._-]+)$',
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

        # ── 3. Direct URL/Domain Recognition ──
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
