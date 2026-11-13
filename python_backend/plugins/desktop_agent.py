import os
import platform
import subprocess
import shutil
import glob
from typing import List, Dict, Any, Optional
from plugins.base_plugin import BasePlugin

class DesktopAgent(BasePlugin):
    """
    Intelligent Desktop & OS Automation Agent.
    Handles application window management, focus switching, system hotkeys,
    keystroke injection, and automated file workspace workflows across macOS and Windows.
    """

    @property
    def name(self) -> str:
        return "desktop_agent"

    def get_capabilities(self) -> list[str]:
        return [
            "launch_and_focus",
            "focus_window",
            "send_hotkey",
            "type_into_window",
            "organize_directory",
            "list_open_windows"
        ]

    def execute(self, action: str, params: dict) -> str:
        """Route desktop actions."""
        try:
            if action == "launch_and_focus":
                app_name = params.get("app_name", "")
                target_path = params.get("target_path", "")
                return self.launch_and_focus(app_name, target_path)

            elif action == "focus_window":
                window_name = params.get("window_name", "")
                return self.focus_window(window_name)

            elif action == "send_hotkey":
                keys = params.get("keys", [])
                return self.send_hotkey(keys)

            elif action == "type_into_window":
                text = params.get("text", "")
                return self.type_into_window(text)

            elif action == "organize_directory":
                source_dir = params.get("source_dir", "~/Downloads")
                target_dir = params.get("target_dir", "~/Documents/Organized")
                pattern = params.get("pattern", "*.*")
                return self.organize_directory(source_dir, target_dir, pattern)

            elif action == "list_open_windows":
                return self.list_open_windows()

            else:
                return f"Unsupported desktop agent action: '{action}'"

        except Exception as e:
            return f"Desktop Agent Error: {str(e)}"

    def launch_and_focus(self, app_name: str, target_path: str = "") -> str:
        """Launch an application and bring its window to the foreground."""
        os_name = platform.system()
        try:
            if os_name == "Darwin":
                cmd = ["open", "-a", app_name]
                if target_path:
                    cmd.append(os.path.expanduser(target_path))
                subprocess.Popen(cmd)
                # Ensure window focus via AppleScript
                sc = f'tell application "{app_name}" to activate'
                subprocess.run(["osascript", "-e", sc], capture_output=True, timeout=3)
                return f"Launched and focused '{app_name}'."
            elif os_name == "Windows":
                if target_path:
                    os.startfile(os.path.expanduser(target_path))
                else:
                    subprocess.Popen([app_name], shell=True)
                return f"Launched and focused '{app_name}' on Windows."
            else:
                subprocess.Popen([app_name])
                return f"Launched '{app_name}'."
        except Exception as e:
            return f"Failed to launch '{app_name}': {e}"

    def focus_window(self, window_name: str) -> str:
        """Bring a specific application or window title to the foreground."""
        os_name = platform.system()
        try:
            if os_name == "Darwin":
                sc = f'''
                tell application "System Events"
                    set targetProc to first application process whose name contains "{window_name}" or displayed name contains "{window_name}"
                    set frontmost of targetProc to true
                end tell
                '''
                res = subprocess.run(["osascript", "-e", sc], capture_output=True, text=True, timeout=5)
                if res.returncode == 0:
                    return f"Switched focus to '{window_name}' window."
                else:
                    # Fallback to direct application activate
                    subprocess.run(["osascript", "-e", f'tell application "{window_name}" to activate'], capture_output=True)
                    return f"Activated '{window_name}'."
            elif os_name == "Windows":
                import ctypes
                user32 = ctypes.windll.user32
                hwnd = user32.FindWindowW(None, window_name)
                if hwnd:
                    user32.SetForegroundWindow(hwnd)
                    return f"Focused window '{window_name}'."
                return f"Could not find active window named '{window_name}'."
            else:
                return f"Focusing window '{window_name}' is not supported on this OS."
        except Exception as e:
            return f"Focus window error: {e}"

    def send_hotkey(self, keys: List[str]) -> str:
        """
        Dispatches system hotkeys (e.g. ['command', 's'] or ['ctrl', 'f12']).
        """
        os_name = platform.system()
        if not keys:
            return "No keys provided."

        try:
            if os_name == "Darwin":
                # Convert keys into AppleScript keystroke/key code
                key_char = keys[-1].lower()
                modifiers = []
                for k in keys[:-1]:
                    k_lower = k.lower()
                    if k_lower in ["command", "cmd"]: modifiers.append("command down")
                    elif k_lower in ["shift"]: modifiers.append("shift down")
                    elif k_lower in ["control", "ctrl"]: modifiers.append("control down")
                    elif k_lower in ["option", "alt"]: modifiers.append("option down")

                mod_str = "{" + ", ".join(modifiers) + "}" if modifiers else ""
                using_clause = f" using {mod_str}" if modifiers else ""
                sc = f'tell application "System Events" to keystroke "{key_char}"{using_clause}'
                subprocess.run(["osascript", "-e", sc], capture_output=True, timeout=3)
                return f"Dispatched hotkey: {' + '.join(keys)}."
            elif os_name == "Windows":
                # Using PyAutoGUI or ctypes if available
                try:
                    import pyautogui
                    pyautogui.hotkey(*keys)
                    return f"Dispatched hotkey on Windows: {' + '.join(keys)}."
                except ImportError:
                    return "PyAutoGUI required for Windows hotkeys."
            else:
                return "Hotkeys not supported on this OS."
        except Exception as e:
            return f"Hotkey dispatch error: {e}"

    def type_into_window(self, text: str) -> str:
        """Types string characters into the currently focused window."""
        os_name = platform.system()
        try:
            if os_name == "Darwin":
                clean_text = text.replace('"', '\\"')
                sc = f'tell application "System Events" to keystroke "{clean_text}"'
                subprocess.run(["osascript", "-e", sc], capture_output=True, timeout=3)
                return f"Typed '{text}' into active window."
            else:
                try:
                    import pyautogui
                    pyautogui.write(text, interval=0.02)
                    return f"Typed '{text}' into active window."
                except ImportError:
                    return "Keyboard automation requires PyAutoGUI."
        except Exception as e:
            return f"Type text error: {e}"

    def organize_directory(self, source_dir: str, target_dir: str, pattern: str = "*.*") -> str:
        """
        Organize and move files matching pattern into a structured target directory.
        """
        src = os.path.expanduser(source_dir)
        dst = os.path.expanduser(target_dir)

        if not os.path.exists(src):
            return f"Source directory '{source_dir}' does not exist."

        os.makedirs(dst, exist_ok=True)
        files = glob.glob(os.path.join(src, pattern))
        moved = 0

        for f in files:
            if os.path.isfile(f):
                shutil.move(f, os.path.join(dst, os.path.basename(f)))
                moved += 1

        return f"Successfully moved {moved} files from '{source_dir}' to '{target_dir}'."

    def list_open_windows(self) -> str:
        """List open running GUI applications."""
        os_name = platform.system()
        try:
            if os_name == "Darwin":
                sc = '''
                tell application "System Events"
                    set procList to (name of every process whose background only is false)
                    return procList
                end tell
                '''
                res = subprocess.run(["osascript", "-e", sc], capture_output=True, text=True, timeout=5)
                if res.returncode == 0:
                    procs = [p.strip() for p in res.stdout.strip().split(",") if p.strip()]
                    return f"**Active Applications ({len(procs)}):**\n" + "\n".join(f"- {p}" for p in procs)
                return "Could not retrieve open windows."
            elif os_name == "Windows":
                import psutil
                gui_procs = set()
                for proc in psutil.process_iter(['name']):
                    try:
                        gui_procs.add(proc.info['name'])
                    except:
                        pass
                return f"Running processes on Windows: {', '.join(list(gui_procs)[:15])}"
            else:
                return "Window listing not supported on this OS."
        except Exception as e:
            return f"List windows error: {e}"
