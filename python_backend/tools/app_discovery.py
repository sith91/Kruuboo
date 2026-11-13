import os
import sys
import platform
import subprocess
import urllib.parse
import difflib
from typing import Dict, Any, Optional, List

class AppDiscoveryEngine:
    """
    Dynamic Application Discovery & Universal UI Automation Engine.
    Discovers all installed applications on the computer across macOS, Windows, and Linux,
    resolves user queries intelligently, executes app-specific GUI automation,
    and falls back to default web search only when the app is not installed.
    """
    _cached_apps: Optional[Dict[str, Dict[str, Any]]] = None

    @classmethod
    def get_installed_apps(cls, force_refresh: bool = False) -> Dict[str, Dict[str, Any]]:
        """Scans the local operating system to discover all installed applications."""
        if cls._cached_apps is not None and not force_refresh:
            return cls._cached_apps

        apps: Dict[str, Dict[str, Any]] = {}
        os_name = platform.system()

        if os_name == "Darwin":
            # Standard macOS application directories
            app_dirs = [
                "/Applications",
                "/System/Applications",
                "/System/Applications/Utilities",
                os.path.expanduser("~/Applications"),
                "/Applications/Utilities"
            ]
            for d in app_dirs:
                if os.path.exists(d):
                    try:
                        for item in os.listdir(d):
                            if item.endswith(".app"):
                                clean_name = item[:-4]
                                lower_name = clean_name.lower().strip()
                                apps[lower_name] = {
                                    "name": clean_name,
                                    "path": os.path.join(d, item),
                                    "category": cls._classify_app(clean_name)
                                }
                    except Exception as e:
                        print(f"[AppDiscovery] Error reading {d}: {e}")

        elif os_name == "Windows":
            # Scan Windows Program Files & Local AppData
            prog_dirs = [
                os.environ.get("ProgramFiles", "C:\\Program Files"),
                os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)"),
                os.path.expanduser("~/AppData/Local/Programs")
            ]
            for pdir in prog_dirs:
                if os.path.exists(pdir):
                    try:
                        for root, dirs, files in os.walk(pdir, topdown=True):
                            # Limit search depth
                            if root[len(pdir):].count(os.sep) > 2:
                                continue
                            for f in files:
                                if f.lower().endswith(".exe") and not any(x in f.lower() for x in ["uninstall", "helper", "crash", "update"]):
                                    clean_name = f[:-4]
                                    apps[clean_name.lower()] = {
                                        "name": clean_name,
                                        "path": os.path.join(root, f),
                                        "category": cls._classify_app(clean_name)
                                    }
                    except Exception:
                        pass

        elif os_name == "Linux":
            # Scan standard XDG desktop entry files
            desktop_dirs = ["/usr/share/applications", os.path.expanduser("~/.local/share/applications")]
            for d in desktop_dirs:
                if os.path.exists(d):
                    try:
                        for item in os.listdir(d):
                            if item.endswith(".desktop"):
                                clean_name = item[:-8]
                                apps[clean_name.lower()] = {
                                    "name": clean_name,
                                    "path": os.path.join(d, item),
                                    "category": cls._classify_app(clean_name)
                                }
                    except Exception:
                        pass

        cls._cached_apps = apps
        return apps

    @classmethod
    def get_app_names(cls) -> List[str]:
        """Returns a list of all discovered application names."""
        apps = cls.get_installed_apps()
        names = set()
        for k, v in apps.items():
            names.add(k)
            names.add(v["name"].lower())
        return sorted(list(names))

    @classmethod
    def resolve_app(cls, query_app: str) -> Optional[Dict[str, Any]]:
        """
        Intelligently resolves a user query string to an installed application.
        Uses exact matching, alias lookup, word-boundary token matching, and strict fuzzy matching.
        """
        if not query_app:
            return None

        apps = cls.get_installed_apps()
        q = query_app.lower().strip()

        # 1. Exact match
        if q in apps:
            return apps[q]

        # 2. Known standard aliases
        aliases = {
            "vscode": ["visual studio code", "code"],
            "code": ["visual studio code", "vscode"],
            "chrome": ["google chrome"],
            "terminal": ["terminal", "iterm", "iterm2"],
            "notes": ["notes", "apple notes"],
            "music": ["apple music", "music", "spotify"],
            "maps": ["maps", "apple maps", "google maps"],
            "calculator": ["calculator", "calc"],
            "antigravity": ["antigravity", "antigravity ide"],
            "browser": ["safari", "google chrome", "firefox", "brave", "edge"],
            "imessage": ["messages"],
            "sms": ["messages"],
            "text": ["messages"]
        }
        if q in aliases:
            for alias in aliases[q]:
                if alias in apps:
                    return apps[alias]

        # 3. Whole-word / Token boundary matching
        for name, info in apps.items():
            if q == name or f" {q} " in f" {name} " or name.startswith(q + " ") or name.endswith(" " + q):
                return info

        # 4. Strict substring match for longer names (>= 4 chars)
        if len(q) >= 4:
            for name, info in apps.items():
                if name.startswith(q) or (len(q) >= 5 and q in name):
                    return info

        # 5. Fuzzy match with strict 0.75 threshold
        if len(q) >= 4:
            matches = difflib.get_close_matches(q, list(apps.keys()), n=1, cutoff=0.75)
            if matches:
                return apps[matches[0]]

        return None

    @classmethod
    def _classify_app(cls, app_name: str) -> str:
        """Classifies an application into an automation category."""
        lower = app_name.lower()
        if any(b in lower for b in ["safari", "chrome", "firefox", "edge", "brave", "arc", "opera", "browser"]):
            return "browser"
        elif any(m in lower for m in ["whatsapp", "telegram", "slack", "viber", "signal", "discord", "messages", "teams"]):
            return "messenger"
        elif any(p in lower for p in ["spotify", "music", "vlc", "quicktime", "youtube"]):
            return "music"
        elif any(n in lower for n in ["note", "notes", "textedit", "pages", "word", "notion", "obsidian", "bear"]):
            return "notes"
        elif any(c in lower for c in ["code", "vscode", "antigravity", "cursor", "terminal", "iterm", "xcode", "studio"]):
            return "developer"
        elif "calc" in lower:
            return "calculator"
        elif "calendar" in lower or "outlook" in lower:
            return "calendar"
        elif "map" in lower:
            return "maps"
        return "generic"

    @classmethod
    def execute_app_action(cls, app_name: str, activity_type: str, details: str) -> str:
        """
        Executes an activity for an application. If the application is installed, runs GUI automation.
        If the application is NOT installed on the computer, falls back to web search on the default browser.
        """
        os_name = platform.system()
        resolved = cls.resolve_app(app_name)
        act_lower = activity_type.lower().strip()
        clean_details = details.strip()

        # Clean conversational prepositions
        for prep in ["to ", "for ", "about ", "on ", "in "]:
            if clean_details.lower().startswith(prep):
                clean_details = clean_details[len(prep):].strip()

        # ── APPLICATION NOT FOUND: FALLBACK TO INTERNET SEARCH ON DEFAULT BROWSER ──
        if not resolved:
            search_query = f"{app_name} {clean_details}".strip() if clean_details else app_name
            encoded_query = urllib.parse.quote(search_query)
            search_url = f"https://www.google.com/search?q={encoded_query}"
            
            if os_name == "Darwin":
                subprocess.Popen(["open", search_url])
            elif os_name == "Windows":
                os.startfile(search_url)
            elif os_name == "Linux":
                subprocess.Popen(["xdg-open", search_url])

            return f"'{app_name}' is not installed on your computer. Searching the web for '{search_query}' in your browser instead."

        # ── APPLICATION FOUND: RUN TAILORED OR UNIVERSAL UI AUTOMATION ──
        real_name = resolved["name"]
        category = resolved["category"]

        # 1. BROWSER AUTOMATION
        if category == "browser":
            if any(a in act_lower for a in ["search", "find", "look up", "research"]):
                search_url = f"https://www.google.com/search?q={clean_details.replace(' ', '+')}"
                if os_name == "Darwin":
                    subprocess.Popen(["open", "-a", real_name, search_url])
                else:
                    subprocess.Popen(["open", search_url])
                return f"Opened {real_name} and searched for '{clean_details}'."
            else:
                url = clean_details if "://" in clean_details else f"https://{clean_details}"
                if os_name == "Darwin":
                    subprocess.Popen(["open", "-a", real_name, url])
                else:
                    subprocess.Popen(["open", url])
                return f"Opened {url} in {real_name}."

        # 2. MESSAGING AUTOMATION
        elif category == "messenger":
            from tools.system_tools import messaging_tool
            return messaging_tool(real_name, recipient=clean_details, message=clean_details)

        # 3. MUSIC & MEDIA AUTOMATION
        elif category == "music":
            if "spotify" in real_name.lower():
                from tools.system_tools import control_media
                return control_media("play", f"{clean_details} on Spotify")
            elif "music" in real_name.lower() or "apple" in real_name.lower():
                from tools.system_tools import control_media
                return control_media("play", clean_details)
            else:
                if os_name == "Darwin":
                    subprocess.Popen(["open", "-a", real_name])
                return f"Opened {real_name}."

        # 4. NOTES & DOCUMENTS AUTOMATION
        elif category == "notes":
            if os_name == "Darwin":
                clean_esc = clean_details.replace('"', '\\"')
                script = f'''
                tell application "Notes"
                    activate
                    tell account 1
                        make new note at default folder with properties {{name:"{clean_esc}", body:"{clean_esc}"}}
                    end tell
                end tell
                '''
                res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=5)
                if res.returncode == 0:
                    return f"Created note in Notes: '{clean_details}'."
            from tools.system_tools import take_note, open_application
            take_note(clean_details)
            open_application(real_name)
            return f"Opened {real_name} and saved note: '{clean_details}'."

        # 5. MAPS AUTOMATION
        elif category == "maps":
            if any(a in act_lower for a in ["navigate", "direction", "route", "drive", "go"]):
                url = f"https://www.google.com/maps/dir/?api=1&destination={clean_details.replace(' ', '+')}"
            else:
                url = f"https://www.google.com/maps/search/{clean_details.replace(' ', '+')}"
            if os_name == "Darwin":
                subprocess.Popen(["open", "-a", real_name, url])
            else:
                subprocess.Popen(["open", url])
            return f"Opened {real_name} for '{clean_details}'."

        # 6. CALCULATOR
        elif category == "calculator":
            if os_name == "Darwin":
                subprocess.Popen(["open", "-a", real_name])
            try:
                clean_expr = clean_details.replace("times", "*").replace("x", "*").replace("divided by", "/").replace("plus", "+").replace("minus", "-")
                result = eval(clean_expr, {"__builtins__": None}, {})
                return f"Opened Calculator. The calculation for {clean_details} is {result}."
            except Exception:
                return f"Opened Calculator."

        # 7. DEVELOPER & WORKSPACE AUTOMATION
        elif category == "developer":
            if os_name == "Darwin":
                subprocess.Popen(["open", "-a", real_name])
            return f"Launched {real_name} workspace."

        # 8. GENERIC INSTALLED APPLICATION AUTOMATION
        else:
            if os_name == "Darwin":
                subprocess.Popen(["open", "-a", real_name])
                if clean_details:
                    clean_esc = clean_details.replace('"', '\\"')
                    script = f'''
                    tell application "{real_name}" to activate
                    delay 0.5
                    tell application "System Events"
                        keystroke "{clean_esc}"
                    end tell
                    '''
                    subprocess.run(["osascript", "-e", script], capture_output=True, timeout=4)
                    return f"Opened {real_name} and entered: '{clean_details}'."
                return f"Opened {real_name}."
            elif os_name == "Windows":
                os.startfile(resolved["path"])
                return f"Opened {real_name}."
            else:
                subprocess.Popen([resolved["path"]])
                return f"Opened {real_name}."
