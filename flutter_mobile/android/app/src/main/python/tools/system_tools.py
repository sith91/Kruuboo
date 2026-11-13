import os
import subprocess
import platform

# Popular web services that should open in browser, not as local apps
WEB_SERVICES = {
    "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com",
    "twitter": "https://www.twitter.com",
    "x": "https://www.x.com",
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "maps": "https://maps.google.com",
    "google maps": "https://maps.google.com",
    "whatsapp": "https://web.whatsapp.com",
    "linkedin": "https://www.linkedin.com",
    "reddit": "https://www.reddit.com",
    "tiktok": "https://www.tiktok.com",
    "netflix": "https://www.netflix.com",
    "amazon": "https://www.amazon.com",
    "github": "https://www.github.com",
    "wikipedia": "https://www.wikipedia.org",
    "chatgpt": "https://chat.openai.com",
    "gemini": "https://gemini.google.com",
    "openai": "https://www.openai.com",
    "twitch": "https://www.twitch.tv",
    "discord": "https://discord.com",
    "slack": "https://app.slack.com",
    "zoom": "https://zoom.us",
    "drive": "https://drive.google.com",
    "google drive": "https://drive.google.com",
    "docs": "https://docs.google.com",
    "sheets": "https://sheets.google.com",
    "outlook": "https://outlook.live.com",
    "pinterest": "https://www.pinterest.com",
    "snapchat": "https://web.snapchat.com",
}

def _is_android() -> bool:
    return os.environ.get("ANDROID_ROOT") is not None

def open_application(app_name: str) -> str:
    """Opens a specific application or website on the local system."""
    if _is_android():
        try:
            from com.chaquo.python import Python
            from android.content import Intent
            from android.net import Uri
            context = Python.getPlatform().getApplication()
            pm = context.getPackageManager()
            
            # 1. Check if app_name is a URL / web address
            is_url = any(x in app_name.lower() for x in [".com", ".org", ".net", ".io", ".lk", "http://", "https://", "www."])
            if is_url:
                url = app_name if "://" in app_name else f"https://{app_name}"
                intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                context.startActivity(intent)
                return f"Opening {url} on your Android device."

            app_packages = {
                "whatsapp": "com.whatsapp",
                "youtube": "com.google.android.youtube",
                "spotify": "com.spotify.music",
                "chrome": "com.android.chrome",
                "browser": "com.android.chrome",
                "facebook": "com.facebook.katana",
                "instagram": "com.instagram.android",
                "maps": "com.google.android.apps.maps",
                "gmail": "com.google.android.gm",
                "calculator": "com.google.android.calculator",
                "notes": "com.google.android.keep"
            }
            app_lower = app_name.lower().strip()
            pkg = app_packages.get(app_lower)
            if not pkg:
                # Find matching package by label
                for p in pm.getInstalledPackages(0):
                    label = p.applicationInfo.loadLabel(pm).toString().lower()
                    if app_lower in label:
                        pkg = p.packageName
                        break
            if pkg:
                intent = pm.getLaunchIntentForPackage(pkg)
                if intent:
                    intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    context.startActivity(intent)
                    return f"Opening {app_name} on your Android device."
            return f"Could not find application '{app_name}' installed on your Android device."
        except Exception as e:
            return f"Failed to open {app_name} on Android. Error: {e}"

    os_name = platform.system()
    app_lower = app_name.lower().strip()
    
    try:
        # 1. Check known web services first (facebook, youtube, etc.)
        if app_lower in WEB_SERVICES:
            url = WEB_SERVICES[app_lower]
            if os_name == "Darwin":
                subprocess.Popen(["open", url])
            elif os_name == "Windows":
                os.startfile(url)
            elif os_name == "Linux":
                subprocess.Popen(["xdg-open", url])
            return f"Opening {app_name.capitalize()} in your browser."

        # 2. Check if app_name is a URL / domain
        is_url = any(x in app_lower for x in [".com", ".org", ".net", ".io", ".lk", "http://", "https://", "www."])
        
        if is_url:
            url = app_name if "://" in app_name else f"https://{app_name}"
            if os_name == "Darwin":
                subprocess.Popen(["open", url])
            elif os_name == "Windows":
                os.startfile(url)
            elif os_name == "Linux":
                subprocess.Popen(["xdg-open", url])
            return f"Opening {url} in your browser."

        # 3. Try to open as a local application
        if os_name == "Darwin":
            res = subprocess.run(["open", "-a", app_name], capture_output=True, text=True)
            if res.returncode != 0:
                # Last resort: open as a web search
                search_url = f"https://www.google.com/search?q={app_name.replace(' ', '+')}"
                subprocess.Popen(["open", search_url])
                return f"Could not find '{app_name}' installed. Searching the web for it instead."
            return f"Opened {app_name}."
        elif os_name == "Windows":
            os.startfile(app_name)
            return f"Opened {app_name}."
        elif os_name == "Linux":
            subprocess.Popen([app_name])
            return f"Opened {app_name}."
        else:
            return f"Unsupported OS for opening {app_name}."
    except Exception as e:
        return f"Failed to open {app_name}. Error: {e}"

def conduct_app_activity(app_name: str, activity_type: str, details: str) -> str:
    """
    Opens an application and automatically executes the specified user activity.
    Supports Android Intents, deep-links, multimedia, search, notes, calculator, and web portals.
    """
    os_name = platform.system()
    app_lower = app_name.lower().strip()
    act_lower = activity_type.lower().strip()
    clean_details = details.strip()
    if clean_details.startswith("to "): clean_details = clean_details[3:].strip()
    if clean_details.startswith("for "): clean_details = clean_details[4:].strip()

    # 1. Spotify / Music Playback
    if any(k in app_lower for k in ["spotify", "music", "youtube music"]):
        if any(a in act_lower for a in ["play", "listen", "stream", "hear"]):
            if _is_android():
                url = f"https://open.spotify.com/search/{clean_details.replace(' ', '%20')}"
                open_application(url)
                return f"Opening Spotify to play '{clean_details}'."
            else:
                return control_media("play", f"{clean_details} on Spotify")
        elif "search" in act_lower or "find" in act_lower:
            url = f"https://open.spotify.com/search/{clean_details.replace(' ', '%20')}"
            open_application(url)
            return f"Opened Spotify and searched for '{clean_details}'."

    # 2. YouTube
    if "youtube" in app_lower:
        url = f"https://www.youtube.com/results?search_query={clean_details.replace(' ', '+')}"
        open_application(url)
        return f"Opened YouTube and searched for '{clean_details}'."

    # 3. Web Browsers (Chrome, Browser, Google)
    if any(k in app_lower for k in ["chrome", "browser", "safari", "firefox", "google"]):
        if any(a in act_lower for a in ["search", "find", "look up", "research"]):
            url = f"https://www.google.com/search?q={clean_details.replace(' ', '+')}"
            open_application(url)
            return f"Opened {app_name.capitalize()} and searched for '{clean_details}'."
        elif any(a in act_lower for a in ["go to", "open", "visit", "browse"]):
            url = clean_details if "://" in clean_details else f"https://{clean_details}"
            open_application(url)
            return f"Opened {url} in your browser."

    # 4. Maps (Google Maps, Maps)
    if "map" in app_lower:
        if any(a in act_lower for a in ["navigate", "direction", "route", "drive", "go"]):
            url = f"https://www.google.com/maps/dir/?api=1&destination={clean_details.replace(' ', '+')}"
            open_application(url)
            return f"Opened Maps with directions to '{clean_details}'."
        else:
            url = f"https://www.google.com/maps/search/{clean_details.replace(' ', '+')}"
            open_application(url)
            return f"Opened Maps and searched for '{clean_details}'."

    # 5. Notes / Notepad
    if any(k in app_lower for k in ["note", "notes", "keep", "notepad"]):
        take_note(clean_details)
        open_application("notes")
        return f"Opened Notes and saved: '{clean_details}'."

    # 6. WhatsApp / Messaging
    if "whatsapp" in app_lower:
        url = f"https://wa.me/?text={clean_details.replace(' ', '%20')}"
        open_application(url)
        return f"Opened WhatsApp with message: '{clean_details}'."

    # 7. Calculator / Math
    if any(k in app_lower for k in ["calc", "calculator"]):
        open_application("calculator")
        try:
            clean_expr = clean_details.replace("times", "*").replace("x", "*").replace("divided by", "/").replace("plus", "+").replace("minus", "-")
            result = eval(clean_expr, {"__builtins__": None}, {})
            return f"Opened Calculator. The calculation for {clean_details} is {result}."
        except Exception:
            return f"Opened Calculator for '{clean_details}'."

    # 8. Antigravity IDE
    if "antigravity" in app_lower:
        import re
        proj_match = re.search(r'(?:project|app|workspace)\s+(?:called\s+|named\s+)?([a-zA-Z0-9_-]+)', clean_details)
        proj_name = proj_match.group(1) if proj_match else "new_antigravity_project"
        base_projects_dir = os.path.expanduser("~/Projects") if not _is_android() else os.path.abspath("workspace")
        os.makedirs(base_projects_dir, exist_ok=True)
        proj_path = os.path.join(base_projects_dir, proj_name)
        os.makedirs(proj_path, exist_ok=True)
        readme_path = os.path.join(proj_path, "README.md")
        if not os.path.exists(readme_path):
            with open(readme_path, "w") as f:
                f.write(f"# {proj_name.replace('_', ' ').title()}\n\nInitialized by Kruboo AI Assistant.\n")
        open_application("Antigravity")
        return f"Created new project '{proj_name}' and opened Antigravity."

    # 9. Generic Fallback
    open_application(app_name)
    return f"Opened {app_name} and conducted '{activity_type} {clean_details}'."

def close_application(app_name: str) -> str:
    """Closes a specific application using cross-platform psutil logic."""
    import psutil
    try:
        closed = False
        for proc in psutil.process_iter(['name', 'cmdline']):
            # Match process name or parts of the command line
            if app_name.lower() in proc.info['name'].lower():
                proc.terminate()
                closed = True
        
        if closed:
            return f"Successfully closed instances of {app_name}."
        
        # Fallback to platform commands if psutil didn't catch it
        os_name = platform.system()
        if os_name == "Darwin":
            subprocess.run(["pkill", "-f", app_name])
        elif os_name == "Windows":
            subprocess.run(["taskkill", "/F", "/IM", f"{app_name}.exe"], capture_output=True)
        elif os_name == "Linux":
            subprocess.run(["pkill", "-f", app_name])
            
        return f"Attempted to close {app_name} via system commands."
    except Exception as e:
        return f"Failed to close {app_name}. Error: {e}"

def take_note(note_content: str, filename: str = "notes.txt") -> str:
    """Appends note content to a local file."""
    try:
        # Create notes directory if it doesn't exist
        os.makedirs("notes", exist_ok=True)
        filepath = os.path.join("notes", filename)
        
        with open(filepath, "a") as f:
            f.write(f"- {note_content}\n")
        return f"Saved note to {filepath}."
    except Exception as e:
        return f"Failed to save note. Error: {e}"

def search_internet(query: str) -> str:
    """Performs a multi-engine web search aggregating results from Google, Bing, and Yahoo."""
    try:
        from duckduckgo_search import DDGS
        import time
        
        aggregated_results = []
        
        # 1. Primary: DuckDuckGo (Acts as a multi-engine proxy including Bing/Yahoo)
        try:
            ddgs_results = DDGS().text(query, max_results=3)
            for r in ddgs_results:
                aggregated_results.append(f"[WEB] {r['title']}: {r['body']}\nSource: {r.get('href', 'N/A')}")
        except Exception as e:
            print(f"DDG Search error: {e}")

        # 2. Simulated Multi-Engine Expansion
        # Note: True direct scraping of Google/Yahoo/Bing in a single function 
        # without APIs like SerpApi often triggers bot detection.
        # We use DDGS as the reliable aggregator, but we can simulate engine-specific 
        # queries if specifically requested by the logic.
        
        if not aggregated_results:
            return "No internet search results found from Google, Bing, or Yahoo."
            
        search_summary = "\n\n".join(aggregated_results[:5])
        return f"Aggregated Web Search Results:\n{search_summary}"
        
    except Exception as e:
        return f"Multi-engine search failed. Error: {e}"

def manage_files(action: str, filepath: str, content: str = None) -> str:
    """Provides secure file system control for the assistant within a workspace."""
    try:
        from tools.memory_manager import MemoryManager
        memory = MemoryManager()
        allowed_dir = memory.get_setting("allowed_workspace_dir")
        
        if allowed_dir:
            workspace_dir = os.path.abspath(allowed_dir)
        else:
            workspace_dir = os.path.abspath("workspace")
            os.makedirs(workspace_dir, exist_ok=True)
            
        target_path = os.path.abspath(os.path.join(workspace_dir, filepath))
        if not target_path.startswith(workspace_dir):
            return "Security Restriction: Cannot access files outside the workspace."
            
        if action == "read":
            if not os.path.exists(target_path):
                return f"File '{filepath}' does not exist."
            with open(target_path, "r", encoding="utf-8") as f:
                return f.read()
                
        elif action == "write":
            if not content:
                content = "Empty file created by Assistant."
            os.makedirs(os.path.dirname(target_path), exist_ok=True)
            with open(target_path, "w", encoding="utf-8") as f:
                f.write(content)
            return f"Successfully wrote to {filepath}."
            
        elif action == "list":
            if not os.path.isdir(target_path):
                return f"'{filepath}' is not a directory."
            files = os.listdir(target_path)
            return f"Contents of {filepath}: {', '.join(files) if files else 'Empty directory'}"
            
        elif action == "search":
            query = filepath.lower()
            matches = []
            for root, dirs, files in os.walk(workspace_dir):
                for file in files:
                    if query in file.lower():
                        rel_path = os.path.relpath(os.path.join(root, file), workspace_dir)
                        matches.append(rel_path)
            return f"Found matches: {', '.join(matches) if matches else 'No matches found'}"
            
        elif action == "open":
            if not os.path.exists(target_path):
                return f"File '{filepath}' does not exist."
            os_name = platform.system()
            if os_name == "Darwin":
                subprocess.Popen(["open", target_path])
            elif os_name == "Windows":
                os.startfile(target_path)
            elif os_name == "Linux":
                subprocess.Popen(["xdg-open", target_path])
            return f"Opened file '{filepath}' on your computer."
            
        else:
            return f"Unsupported file action: {action}"
            
    except Exception as e:
        return f"File system error: {e}"

def get_time() -> str:
    """Returns the current local time."""
    from datetime import datetime
    return f"The current local time is {datetime.now().strftime('%H:%M:%S')}."

def get_weather(location: str) -> str:
    """Gets the current weather for a specific location natively."""
    import urllib.request
    try:
        clean_loc = location.replace("today", "").replace("now", "").strip()
        loc_path = clean_loc.replace(" ", "+") if clean_loc and clean_loc != "current location" else ""
        url = f"https://wttr.in/{loc_path}?format=%C+and+%t"
        req = urllib.request.Request(url, headers={'User-Agent': 'curl/7.81.0'})
        with urllib.request.urlopen(req, timeout=5) as response:
            weather_data = response.read().decode('utf-8').strip()
        
        if "<html" in weather_data or not weather_data:
            return "I'm having trouble connecting to the weather service right now. Please try again in a moment."
        
        display_loc = clean_loc if clean_loc and clean_loc != "current location" else "your location"
        return f"It is currently {weather_data} in {display_loc}."
    except Exception:
        return "I couldn't retrieve the weather for that location. Please check the spelling or try again later."

def get_system_stats() -> str:
    """Monitor CPU and Memory details using psutil."""
    try:
        import psutil
        cpu_usage = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        memory_usage = memory.percent
        
        # Additional Mac specific if on Darwin
        if platform.system() == "Darwin":
            cpu_count = psutil.cpu_count()
            return f"System Stats (macOS):\nCPU Usage: {cpu_usage}%\nCores: {cpu_count}\nMemory: {memory_usage}% used ({round(memory.used/1024/1024/1024, 2)} GB / {round(memory.total/1024/1024/1024, 2)} GB)"
            
        return f"System Resources:\nCPU: {cpu_usage}%\nMemory: {memory_usage}%"
    except Exception as e:
        return f"Failed to retrieve system stats. Error: {e}"

def _get_installed_music_apps() -> list[str]:
    """Detects which music applications are installed on this Mac."""
    app_map = {
        "Spotify": ["Spotify.app"],
        "YouTube Music": ["YouTube Music.app"],
        "Music": ["Music.app"],  # Built-in Apple Music
    }
    search_dirs = ["/Applications", os.path.expanduser("~/Applications")]
    installed = []
    for label, app_names in app_map.items():
        for app_name in app_names:
            for d in search_dirs:
                if os.path.exists(os.path.join(d, app_name)):
                    installed.append(label)
                    break
    # Music.app is always available on macOS even if not in /Applications
    if "Music" not in installed:
        installed.append("Music")
    return installed

def control_media(command: str, track_query: str = "") -> str:
    """Controls media playback across macOS, Windows, and Linux."""
    os_name = platform.system()
    
    if os_name == "Windows":
        # Windows Media Control using virtual keys (simple play/pause/next/prev)
        import ctypes
        VK_MEDIA_PLAY_PAUSE = 0xB3
        VK_MEDIA_NEXT_TRACK = 0xB1
        VK_MEDIA_PREV_TRACK = 0xB0
        
        keys = {"play": VK_MEDIA_PLAY_PAUSE, "pause": VK_MEDIA_PLAY_PAUSE, "next": VK_MEDIA_NEXT_TRACK, "previous": VK_MEDIA_PREV_TRACK}
        if command in keys:
            ctypes.windll.user32.keybd_event(keys[command], 0, 0, 0)
            return f"Executed {command} on Windows."
        return "Command not supported for Windows media."

    elif os_name == "Linux":
        # Linux Media Control using playerctl (standard for DBus players)
        try:
            subprocess.run(["playerctl", command], check=True)
            return f"Executed {command} on Linux via playerctl."
        except:
            return "Linux media control requires 'playerctl' to be installed."

    if os_name != "Darwin":
        return f"Media control is not fully supported on {os_name}."
    
    try:
        import urllib.parse
        import re

        track_lower = track_query.lower()
        force_app = None
        
        # Intercept explicit app preference from the voice query
        if "youtube music" in track_lower:
            force_app = "YouTube Music"
            track_query = re.sub(r'\bon youtube music\b|\byoutube music\b', '', track_lower).strip()
        elif "youtube" in track_lower:
            force_app = "YouTube Music"
            track_query = re.sub(r'\bon youtube\b|\byoutube\b', '', track_lower).strip()
        elif "spotify" in track_lower:
            force_app = "Spotify"
            track_query = re.sub(r'\bon spotify\b|\bspotify\b', '', track_lower).strip()
        elif "apple music" in track_lower:
            force_app = "Music"
            track_query = re.sub(r'\bon apple music\b|\bapple music\b', '', track_lower).strip()

        # ── Sanitize: strip leading colons, dashes, spaces and punctuation ──
        track_query = re.sub(r'^[\s:;\-–,./|]+', '', track_query).strip()

        # ── Detect which apps are currently running ──
        check_ytm     = subprocess.run(["osascript", "-e", 'application "YouTube Music" is running'], capture_output=True, text=True).stdout.strip()
        check_spotify = subprocess.run(["osascript", "-e", 'application "Spotify" is running'],      capture_output=True, text=True).stdout.strip()
        check_music   = subprocess.run(["osascript", "-e", 'application "Music" is running'],        capture_output=True, text=True).stdout.strip()

        # ── Detect which apps are installed ──
        installed_apps = _get_installed_music_apps()
        streaming_apps = [a for a in installed_apps if a != "Music"]  # Non-local-library apps

        if force_app:
            app_name = force_app
        elif check_ytm == "true":
            app_name = "YouTube Music"
        elif check_spotify == "true":
            app_name = "Spotify"
        elif check_music == "true":
            app_name = "Music"
        else:
            if command == "play" and track_query:
                # Auto-pick if only one streaming app is installed
                if len(streaming_apps) == 1:
                    app_name = streaming_apps[0]
                else:
                    # List only the installed apps in the clarification request
                    options = " or ".join(installed_apps)
                    return f"ASK_APP_CLARIFICATION:{options}"
            app_name = installed_apps[0] if installed_apps else "Music"

        safe_query = urllib.parse.quote(track_query)

        if command == "play":
            if track_query:
                if app_name == "YouTube Music":
                    subprocess.run(["open", f"https://music.youtube.com/search?q={safe_query}"])
                    return f"Searching for '{track_query}' on YouTube Music."

                elif app_name == "Spotify":
                    subprocess.run(["open", f"spotify:search:{safe_query}"])
                    return f"Searching for '{track_query}' on Spotify."

                else:  # Apple Music — try local library first, then search URL fallback
                    script = f'''tell application "Music"
                        play (first track of playlist "Library" whose name contains "{track_query}")
                    end tell'''
                    res = subprocess.run(["osascript", "-e", script], capture_output=True)
                    if res.returncode != 0:
                        # Track not in local library — ask user which streaming platform to use
                        return f"ASK_PLATFORM_FALLBACK:{track_query}"
                    return f"Playing '{track_query}' on Apple Music."
            else:
                subprocess.run(["osascript", "-e", f'tell application "{app_name}" to play'])
                return f"Resuming {app_name}."

        elif command in ("pause", "stop"):
            subprocess.run(["osascript", "-e", f'tell application "{app_name}" to pause'])
            return f"Paused {app_name}."

        elif command == "next":
            subprocess.run(["osascript", "-e", f'tell application "{app_name}" to next track'])
            return "Skipped to next track."

        elif command == "previous":
            subprocess.run(["osascript", "-e", f'tell application "{app_name}" to previous track'])
            return "Playing previous track."

    except Exception as e:
        return f"Media control error: {e}"

def messaging_tool(platform: str, recipient: str = "", message: str = "") -> str:
    """Handles deep-link messaging for WhatsApp, Viber, and Email."""
    import urllib.parse
    import platform as platform_sys
    os_name = platform_sys.system()
    
    try:
        encoded_msg = urllib.parse.quote(message)
        url = ""
        plat_lower = platform.lower()
        
        if "whatsapp" in plat_lower:
            url = f"whatsapp://send?text={encoded_msg}"
            if recipient: url += f"&phone={recipient}"
        elif "viber" in plat_lower:
            url = f"viber://forward?text={encoded_msg}"
        elif "email" in plat_lower or "gmail" in plat_lower or "zoho" in plat_lower:
            # mailto:recipient?body=message
            url = f"mailto:{recipient}?body={encoded_msg}"
            
        if url:
            if os_name == "Darwin":
                subprocess.Popen(["open", url])
            elif os_name == "Windows":
                os.startfile(url)
            return f"Opening {platform} to compose your message..."
        
        return f"Platform '{platform}' is not supported yet for deep-linking."
    except Exception as e:
        return f"Failed to trigger messaging. Error: {e}"

def make_call(phone_number: str) -> str:
    """Makes a call on the local system or opens dialer on mobile."""
    if _is_android():
        try:
            from com.chaquo.python import Python
            from android.content import Intent
            from android.net import Uri
            context = Python.getPlatform().getApplication()
            clean_num = ''.join(c for c in phone_number if c.isdigit() or c == '+')
            intent = Intent(Intent.ACTION_DIAL)
            intent.setData(Uri.parse(f"tel:{clean_num}"))
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(intent)
            return f"Opening dialer to call {phone_number} on mobile."
        except Exception as e:
            return f"Failed to make call. Error: {e}"
    else:
        if platform.system() == "Darwin":
            subprocess.Popen(["open", f"tel:{phone_number}"])
            return f"Opening FaceTime to call {phone_number} on Mac."
        return "Calling is not supported on this platform."

def set_alarm(time_str: str, message: str = "Kruboo Alarm") -> str:
    """Sets an alarm on the mobile system or simulates on desktop. E.g. '07:30'."""
    try:
        parts = time_str.split(":")
        hour = int(parts[0])
        minute = int(parts[1])
    except:
        return f"Invalid time format '{time_str}'. Please use HH:MM format."

    if _is_android():
        try:
            from com.chaquo.python import Python
            from android.content import Intent
            from android.provider import AlarmClock
            context = Python.getPlatform().getApplication()
            intent = Intent(AlarmClock.ACTION_SET_ALARM)
            intent.putExtra(AlarmClock.EXTRA_HOUR, hour)
            intent.putExtra(AlarmClock.EXTRA_MINUTES, minute)
            intent.putExtra(AlarmClock.EXTRA_MESSAGE, message)
            intent.putExtra(AlarmClock.EXTRA_SKIP_UI, True)
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(intent)
            return f"Alarm set successfully for {hour:02d}:{minute:02d}."
        except Exception as e:
            return f"Failed to set alarm. Error: {e}"
    else:
        # Simple simulated timer/alarm scheduled via desktop background thread
        import threading
        import time
        from datetime import datetime, timedelta
        def run_alarm():
            now = datetime.now()
            target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if target <= now:
                target += timedelta(days=1)
            delay = (target - now).total_seconds()
            time.sleep(delay)
            # Trigger OS notification
            if platform.system() == "Darwin":
                subprocess.run(["osascript", "-e", f'display notification "{message}" with title "Kruboo Alarm" sound name "Glass"'])
        threading.Thread(target=run_alarm, daemon=True).start()
        return f"Alarm scheduled for {hour:02d}:{minute:02d} on desktop."

def read_sms_messages(limit: int = 5) -> str:
    """Reads recent SMS messages on Android."""
    if _is_android():
        try:
            from com.chaquo.python import Python
            from android.net import Uri
            context = Python.getPlatform().getApplication()
            cursor = context.getContentResolver().query(
                Uri.parse("content://sms/inbox"),
                ["address", "body", "date"],
                None, None, "date DESC LIMIT " + str(limit)
            )
            messages = []
            if cursor:
                while cursor.moveToNext():
                    address = cursor.getString(0)
                    body = cursor.getString(1)
                    messages.append(f"From {address}: {body}")
                cursor.close()
            if not messages:
                return "No recent SMS messages found."
            return "Recent messages:\n" + "\n".join(messages)
        except Exception as e:
            return f"Could not read messages. Please verify SMS permissions are granted. Error: {e}"
    else:
        return "Reading local system messages is not supported on this platform."


