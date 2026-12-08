"""
Windows UI Automation Bridge for Grammarly Local.
Replaces Linux x11_bridge / desktop_bridge on Windows to detect focused text boxes,
read their text, get their screen coordinates, and replace text in-place.
"""
from typing import Any, Dict, Optional, Tuple

try:
    import uiautomation as auto
    HAS_UIA = True
except ImportError:
    HAS_UIA = False


def get_focused_text_box_info() -> Optional[Dict[str, Any]]:
    """Return focused text control's text and bounding rect (left, top, right, bottom)."""
    if not HAS_UIA:
        return None
    try:
        with auto.UIAutomationInitializerInThread():
            ctrl = auto.GetFocusedControl()
            if ctrl is None:
                return None
            if ctrl.ControlType not in (
                auto.ControlType.EditControl,
                auto.ControlType.DocumentControl,
            ):
                return None

            rect = ctrl.BoundingRectangle
            bounds: Optional[Tuple[int, int, int, int]] = None
            if rect and rect.width() > 0 and rect.height() > 0:
                bounds = (rect.left, rect.top, rect.right, rect.bottom)

            text = ""
            try:
                vp = ctrl.GetValuePattern()
                if vp is not None:
                    text = vp.Value or ""
            except Exception:
                pass

            if not text:
                try:
                    tp = ctrl.GetTextPattern()
                    if tp is not None:
                        text = tp.DocumentRange.GetText(-1) or ""
                except Exception:
                    pass

            return {"text": text, "rect": bounds, "name": ctrl.Name or ""}
    except Exception:
        return None


def replace_focused_text(new_text: str) -> bool:
    """Replace text in the currently focused Windows text control."""
    if not HAS_UIA:
        return False
    try:
        with auto.UIAutomationInitializerInThread():
            ctrl = auto.GetFocusedControl()
            if ctrl is None:
                return False
            try:
                vp = ctrl.GetValuePattern()
                if vp is not None and not vp.IsReadOnly:
                    vp.SetValue(new_text)
                    return True
            except Exception:
                pass
    except Exception:
        pass
    return False


class WindowsTextBridge:
    """Drop-in Windows replacement for X11TextBridge used by floating_widget.py."""

    @staticmethod
    def get_active_window_id():
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            user32.GetForegroundWindow.restype = wintypes.HWND
            return user32.GetForegroundWindow()
        except Exception:
            return None

    @staticmethod
    def get_clipboard() -> str:
        from PyQt5.QtWidgets import QApplication
        cb = QApplication.clipboard()
        return cb.text() if cb else ""

    @staticmethod
    def set_clipboard(text: str) -> None:
        from PyQt5.QtWidgets import QApplication
        cb = QApplication.clipboard()
        if cb:
            cb.setText(text)

    @staticmethod
    def get_selected_text(win_id=None) -> str:
        try:
            import time
            from pynput.keyboard import Controller, Key

            kb = Controller()
            with kb.pressed(Key.ctrl):
                kb.press("c")
                kb.release("c")
            time.sleep(0.15)
            return WindowsTextBridge.get_clipboard()
        except Exception:
            return WindowsTextBridge.get_clipboard()

    @staticmethod
    def replace_selected_text_in_window(win_id, new_text: str) -> None:
        try:
            import ctypes
            from ctypes import wintypes
            import time
            from pynput.keyboard import Controller, Key

            WindowsTextBridge.set_clipboard(new_text)
            if win_id:
                user32 = ctypes.windll.user32
                user32.SetForegroundWindow.argtypes = [wintypes.HWND]
                user32.SetForegroundWindow(win_id)
                time.sleep(0.1)
            kb = Controller()
            with kb.pressed(Key.ctrl):
                kb.press("v")
                kb.release("v")
        except Exception:
            pass
