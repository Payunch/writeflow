"""
X11 Active Window & Text Selection Bridge for Grammarly Local.
Allows reading selected text from ANY active application and pasting
the corrected text back in-place without the user copying/pasting manually.
"""
import time
import subprocess
from typing import Optional, Tuple

class X11TextBridge:
    """Seamlessly reads and replaces highlighted text in active X11 windows."""

    @staticmethod
    def get_active_window_id() -> Optional[str]:
        """Get the window ID of the currently focused X11 window."""
        try:
            res = subprocess.run(["xdotool", "getactivewindow"], capture_output=True, text=True, timeout=1)
            if res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip()
        except Exception:
            pass
        return None

    @staticmethod
    def get_selected_text(target_window_id: Optional[str] = None) -> str:
        """Grab selected text.
        Strategy 1: Read X11 PRIMARY selection (text highlighted with cursor).
        Strategy 2: If empty, simulate Ctrl+C in target window and read CLIPBOARD.
        """
        # 1. Try X11 PRIMARY selection first (instant, non-intrusive)
        try:
            res = subprocess.run(["xclip", "-o"], capture_output=True, text=True, timeout=1)
            if res.returncode == 0 and res.stdout and res.stdout.strip():
                return res.stdout
        except Exception:
            pass

        # 2. Fallback: Save old clipboard, send Ctrl+C to target window
        old_clip = X11TextBridge.get_clipboard()
        if target_window_id:
            try:
                subprocess.run(["xdotool", "key", "--window", target_window_id, "--clearmodifiers", "ctrl+c"], timeout=1)
                time.sleep(0.06)
                new_clip = X11TextBridge.get_clipboard()
                if new_clip and new_clip != old_clip:
                    return new_clip
            except Exception:
                pass

        # 3. Return whatever is in clipboard if any
        return old_clip or ""

    @staticmethod
    def get_clipboard() -> str:
        """Read standard X11 clipboard."""
        for cmd in [["xclip", "-selection", "clipboard", "-o"], ["xsel", "-b", "-o"]]:
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=1)
                if res.returncode == 0:
                    return res.stdout
            except Exception:
                continue
        return ""

    @staticmethod
    def set_clipboard(text: str) -> bool:
        """Write text to both CLIPBOARD and PRIMARY selections."""
        success = False
        # Set clipboard
        try:
            p = subprocess.Popen(["xclip", "-selection", "clipboard"], stdin=subprocess.PIPE, text=True)
            p.communicate(input=text, timeout=1)
            success = (p.returncode == 0)
        except Exception:
            pass

        # Also set primary
        try:
            p2 = subprocess.Popen(["xclip", "-selection", "primary"], stdin=subprocess.PIPE, text=True)
            p2.communicate(input=text, timeout=1)
        except Exception:
            pass

        return success

    @staticmethod
    def replace_selected_text_in_window(window_id: str, new_text: str) -> bool:
        """Focus the target window and simulate Ctrl+V to overwrite the highlighted text."""
        if not new_text or not window_id:
            return False

        # 1. Put replacement text in clipboard
        X11TextBridge.set_clipboard(new_text)

        # 2. Refocus target window
        try:
            subprocess.run(["xdotool", "windowactivate", "--sync", window_id], timeout=1)
            time.sleep(0.04)
        except Exception:
            pass

        # 3. Paste replacement text into focused document/input
        try:
            subprocess.run(["xdotool", "key", "--window", window_id, "--clearmodifiers", "ctrl+v"], timeout=1)
            return True
        except Exception:
            try:
                subprocess.run(["xdotool", "key", "--clearmodifiers", "ctrl+v"], timeout=1)
                return True
            except Exception:
                return False