import platform
import subprocess
from typing import Tuple, Optional, Dict, Any

class SpatialGroundingEngine:
    """
    Spatial Grounding & Visual Coordinate Execution Engine.
    Maps Astra's normalized bounding boxes [ymin, xmin, ymax, xmax] and point coordinates [y, x]
    (scale 0 to 1000) to host screen pixel coordinates across macOS, Windows, and Linux.
    """

    @classmethod
    def get_screen_resolution(cls) -> Tuple[int, int]:
        """Returns (width, height) of the primary display."""
        os_name = platform.system()
        try:
            if os_name == "Darwin":
                # Use system_profiler or osascript to get primary display resolution
                sc = 'tell application "Finder" to get bounds of window of desktop'
                res = subprocess.run(["osascript", "-e", sc], capture_output=True, text=True, timeout=3)
                if res.returncode == 0 and res.stdout.strip():
                    parts = [int(p.strip()) for p in res.stdout.strip().split(",") if p.strip()]
                    if len(parts) >= 4:
                        return (parts[2] - parts[0], parts[3] - parts[1])
            elif os_name == "Windows":
                import ctypes
                user32 = ctypes.windll.user32
                user32.SetProcessDPIAware()
                return (user32.GetSystemMetrics(0), user32.GetSystemMetrics(1))
            else:
                import pyautogui
                return pyautogui.size()
        except Exception:
            pass

        try:
            import pyautogui
            return pyautogui.size()
        except Exception:
            return (1920, 1080)

    @classmethod
    def normalized_to_pixel(cls, norm_x: float, norm_y: float) -> Tuple[int, int]:
        """
        Converts normalized coordinates (0 to 1000) to physical display pixel coordinates.
        Clamps values within valid display bounds.
        """
        w, h = cls.get_screen_resolution()
        clamped_x = max(0.0, min(1000.0, float(norm_x)))
        clamped_y = max(0.0, min(1000.0, float(norm_y)))
        
        pixel_x = int((clamped_x / 1000.0) * w)
        pixel_y = int((clamped_y / 1000.0) * h)
        return (pixel_x, pixel_y)

    @classmethod
    def click_at(cls, norm_x: float, norm_y: float, button: str = "left") -> str:
        """Clicks at normalized coordinates on the screen."""
        px, py = cls.normalized_to_pixel(norm_x, norm_y)
        os_name = platform.system()
        
        try:
            if os_name == "Darwin":
                # AppleScript / cliclick or PyAutoGUI
                try:
                    import pyautogui
                    pyautogui.click(px, py, button=button)
                    return f"Clicked at coordinates ({px}, {py}) [normalized: {norm_x}, {norm_y}]."
                except Exception:
                    # AppleScript fallback using System Events
                    sc = f'''
                    tell application "System Events"
                        click at {{{px}, {py}}}
                    end tell
                    '''
                    subprocess.run(["osascript", "-e", sc], capture_output=True, timeout=3)
                    return f"Dispatched click at ({px}, {py})."
            else:
                import pyautogui
                pyautogui.click(px, py, button=button)
                return f"Clicked at ({px}, {py})."
        except Exception as e:
            return f"Failed to click at ({norm_x}, {norm_y}): {e}"

    @classmethod
    def type_at(cls, norm_x: float, norm_y: float, text: str) -> str:
        """Clicks at normalized coordinates and types text into the focused element."""
        click_res = cls.click_at(norm_x, norm_y)
        import time
        time.sleep(0.3)
        
        os_name = platform.system()
        clean_text = text.replace('"', '\\"')
        
        try:
            if os_name == "Darwin":
                sc = f'''
                tell application "System Events"
                    keystroke "{clean_text}"
                end tell
                '''
                subprocess.run(["osascript", "-e", sc], capture_output=True, timeout=3)
                return f"{click_res} Typed: '{text}'."
            else:
                import pyautogui
                pyautogui.write(text, interval=0.02)
                return f"{click_res} Typed: '{text}'."
        except Exception as e:
            return f"Type error: {e}"

    @classmethod
    def drag(cls, start_norm: Tuple[float, float], end_norm: Tuple[float, float], duration: float = 0.5) -> str:
        """Drags from start coordinates to end coordinates."""
        sx, sy = cls.normalized_to_pixel(start_norm[0], start_norm[1])
        ex, ey = cls.normalized_to_pixel(end_norm[0], end_norm[1])
        try:
            import pyautogui
            pyautogui.moveTo(sx, sy)
            pyautogui.dragTo(ex, ey, duration=duration, button="left")
            return f"Dragged from ({sx}, {sy}) to ({ex}, {ey})."
        except Exception as e:
            return f"Drag error: {e}"
