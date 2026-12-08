"""
Grammarly Local Desktop Daemon.
The ultimate native Linux Grammarly experience:
- Global Hotkeys (<ctrl>+<alt>+g to fix in-place anywhere in Linux)
- Draggable floating G-pill staying on top of all windows
- System Tray integration with instant actions
- 100% offline local processing
"""
import sys
import os
import threading
from pathlib import Path

# Ensure paths
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

import faulthandler
faulthandler.enable()

from PyQt5.QtCore import QTimer, pyqtSignal, QObject, QAbstractNativeEventFilter
from PyQt5.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PyQt5.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QAction

from grammarly_local.engine import GrammarlyLocalEngine
from grammarly_local.floating_widget import GrammarlyPill
from grammarly_local.x11_bridge import X11TextBridge

class HotkeyBridge(QObject):
    hotkey_fix = pyqtSignal()
    hotkey_toggle = pyqtSignal()
    hotkey_formal = pyqtSignal()
    hotkey_premium = pyqtSignal()

def create_tray_icon_pixmap() -> QPixmap:
    pix = QPixmap(32, 32)
    pix.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setBrush(QColor(16, 185, 129)) # Emerald green
    painter.setPen(QColor(6, 182, 212))
    painter.drawEllipse(2, 2, 28, 28)
    painter.setPen(QColor(11, 15, 25))
    font = QFont("Inter", 16, QFont.Bold)
    painter.setFont(font)
    painter.drawText(pix.rect(), 0x0084, "G") # AlignCenter
    painter.end()
    return pix

def run_hotkey_listener(bridge: HotkeyBridge):
    """Run pynput global hotkey listener in background thread."""
    try:
        from pynput import keyboard
        hotkeys = keyboard.GlobalHotKeys({
            '<ctrl>+<alt>+g': bridge.hotkey_fix.emit,
            '<ctrl>+<alt>+h': bridge.hotkey_toggle.emit,
            '<ctrl>+<alt>+f': bridge.hotkey_formal.emit,
            '<ctrl>+<alt>+p': bridge.hotkey_premium.emit,
        })
        hotkeys.start()
        hotkeys.join()
    except Exception as e:
        print(f"  ⚠️ [Grammarly Daemon] Global hotkey listener notice: {e}")

def main():
    # Enforce X11 platform plugin for PyQt5 on Linux only
    if sys.platform.startswith("linux"):
        os.environ["QT_QPA_PLATFORM"] = "xcb"

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    print("  ✨ Initializing Grammarly Local Desktop Daemon...")
    engine = GrammarlyLocalEngine.get_instance()

    # Create Floating G-Pill
    pill = GrammarlyPill(engine)
    pill.show()

    # Create System Tray Icon
    tray = QSystemTrayIcon(QIcon(create_tray_icon_pixmap()), app)
    tray_menu = QMenu()
    tray_menu.setStyleSheet("""
        QMenu {
            background: #111827;
            color: #f9fafb;
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 8px;
            padding: 6px;
            font-family: 'Inter', sans-serif;
            font-size: 13px;
        }
        QMenu::item {
            padding: 6px 18px;
            border-radius: 4px;
        }
        QMenu::item:selected {
            background: #10b981;
            color: #0b0f19;
            font-weight: 600;
        }
    """)

    toggle_pill_action = tray_menu.addAction("Toggle Floating G-Widget")
    toggle_pill_action.triggered.connect(lambda: pill.setVisible(not pill.isVisible()))

    fix_action = tray_menu.addAction("✨ Fix Selected Text In-Place (Ctrl+Alt+G)")
    fix_action.triggered.connect(pill.trigger_instant_in_place_fix)

    premium_action = tray_menu.addAction("🌟 Premium Phrasing Polish (Ctrl+Alt+P)")
    premium_action.triggered.connect(pill.trigger_instant_premium_phrasing)

    formal_action = tray_menu.addAction("👔 Make Formal In-Place (Ctrl+Alt+F)")
    formal_action.triggered.connect(lambda: pill.trigger_in_place_rewrite("formal"))

    clip_action = tray_menu.addAction("📋 Fix Clipboard Text")
    clip_action.triggered.connect(pill._fix_clipboard)

    studio_action = tray_menu.addAction("🌐 Open Grammarly Web Studio")
    studio_action.triggered.connect(pill._open_web_studio)

    tray_menu.addSeparator()

    quit_action = tray_menu.addAction("❌ Quit Grammarly")
    quit_action.triggered.connect(app.quit)

    tray.setContextMenu(tray_menu)
    tray.setToolTip("Grammarly Local — Sovereign AI Writing Assistant (Active)")
    tray.show()

    # Global Hotkey Thread
    bridge = HotkeyBridge()
    bridge.hotkey_fix.connect(pill.trigger_instant_in_place_fix)
    bridge.hotkey_toggle.connect(pill.toggle_popover)
    bridge.hotkey_formal.connect(lambda: pill.trigger_in_place_rewrite("formal"))
    bridge.hotkey_premium.connect(pill.trigger_instant_premium_phrasing)

    if sys.platform.startswith("win"):
        import ctypes
        from ctypes import wintypes

        def _win_hotkey_loop(bridge_obj):
            import time
            user32 = ctypes.windll.user32
            VK_CONTROL = 0x11
            VK_MENU = 0x12
            keys = [(ord("G"), 1), (ord("H"), 2), (ord("F"), 3), (ord("P"), 4)]
            pressed = set()
            while True:
                ctrl = (user32.GetAsyncKeyState(VK_CONTROL) & 0x8000) != 0
                alt = (user32.GetAsyncKeyState(VK_MENU) & 0x8000) != 0
                for vk, hid in keys:
                    down = ctrl and alt and ((user32.GetAsyncKeyState(vk) & 0x8000) != 0)
                    if down and hid not in pressed:
                        pressed.add(hid)
                        if hid == 1:
                            bridge_obj.hotkey_fix.emit()
                        elif hid == 2:
                            bridge_obj.hotkey_toggle.emit()
                        elif hid == 3:
                            bridge_obj.hotkey_formal.emit()
                        elif hid == 4:
                            bridge_obj.hotkey_premium.emit()
                    elif not down and hid in pressed:
                        pressed.discard(hid)
                time.sleep(0.03)

        threading.Thread(target=_win_hotkey_loop, args=(bridge,), daemon=True).start()
    else:
        hotkey_thread = threading.Thread(target=run_hotkey_listener, args=(bridge,), daemon=True)
        hotkey_thread.start()

    print("\n" + "=" * 65)
    print(" 🚀 GRAMMARLY LOCAL DESKTOP DAEMON ACTIVE")
    print("=" * 65)
    print(" • Floating Widget   : Active on screen (bottom-right)")
    print(" • Global Hotkey     : <Ctrl+Alt+G> to Fix Selected Text In-Place")
    print(" • Premium Phrasing  : <Ctrl+Alt+P> to Apply Fluent Phrasing In-Place")
    print(" • HUD Popover       : <Ctrl+Alt+H> to Toggle Grammarly Card")
    print(" • Formal Rewrite    : <Ctrl+Alt+F> to Make Formal In-Place")
    print(" • Web Studio        : http://localhost:8000/grammarly")
    print("=" * 65 + "\n")

    sys.exit(app.exec_())

if __name__ == "__main__":
    main()