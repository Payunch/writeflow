"""
PyQt5 Native Floating Widget & In-Place HUD Popover for Grammarly Local.
Provides a real floating desktop experience like Grammarly on Mac/Windows:
- Floating draggable G-pill on top of all windows
- Error badge indicator (🔴 count / 🟢 clean)
- Popover HUD with score gauge, issue cards, and 1-click in-place replacements
- Seamless active window injection via xdotool & X11TextBridge
"""
import sys
import os
from pathlib import Path
from typing import Optional, Dict, Any, List

# Ensure package is in path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from PyQt5.QtCore import Qt, QPoint, QRect, QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QColor, QPainter, QBrush, QPen, QFont, QLinearGradient, QCursor, QIcon
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QScrollArea, QFrame, QMenu, QAction, QGraphicsDropShadowEffect, QSizePolicy
)

from grammarly_local.engine import GrammarlyLocalEngine
if sys.platform.startswith("win"):
    from grammarly_local.windows_bridge import WindowsTextBridge as X11TextBridge
else:
    from grammarly_local.x11_bridge import X11TextBridge

class WorkerSignals(QObject):
    analysis_ready = pyqtSignal(dict, str, str) # result_dict, target_window_id, original_text
    fix_complete = pyqtSignal(str)              # status_msg

class GrammarlyPill(QWidget):
    """Floating draggable G-icon widget staying on top of all windows."""

    def __init__(self, engine: GrammarlyLocalEngine, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.target_window_id = None
        self.current_text = ""
        self.current_analysis = None
        self.issue_count = 0
        self.popover = None
        self.signals = WorkerSignals()
        self.signals.analysis_ready.connect(self._on_analysis_ready)

        # Frameless, transparent, always-on-top tool window
        self.setWindowFlags(
            Qt.WindowStaysOnTopHint |
            Qt.FramelessWindowHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(54, 54)

        # Drag tracking
        self.dragging = False
        self.drag_position = QPoint()

        # Position at bottom-right of primary screen
        self._set_default_position()

        # Pulse timer for error alerts
        self.pulse_phase = 0
        self.pulse_timer = QTimer(self)
        self.pulse_timer.timeout.connect(self._on_pulse)

    def _track_windows_textbox(self):
        if getattr(self, "dragging", False) or getattr(self, "_win_tracking_busy", False):
            return
        self._win_tracking_busy = True
        import threading

        def _worker():
            try:
                from grammarly_local.windows_bridge import get_focused_text_box_info
                info = get_focused_text_box_info()
                if info and info.get("rect"):
                    left, top, right, bottom = info["rect"]
                    if right - left > 80 and bottom - top > 30:
                        x = max(0, right - self.width() - 10)
                        y = max(0, bottom - self.height() - 10)
                        QTimer.singleShot(0, lambda: self.move(x, y))
            except Exception:
                pass
            finally:
                self._win_tracking_busy = False

        threading.Thread(target=_worker, daemon=True).start()

    def _set_default_position(self):
        screen = QApplication.primaryScreen().geometry()
        self.move(screen.width() - 85, screen.height() - 170)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.drag_position = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.RightButton:
            self._show_context_menu(event.globalPos())
        elif event.button() == Qt.MiddleButton:
            # Middle click: Instant in-place fix
            self.trigger_instant_in_place_fix()

    def mouseMoveEvent(self, event):
        if self.dragging and event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self.drag_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            # If clicked without substantial dragging, toggle popover
            dist = (event.globalPos() - (self.pos() + self.drag_position)).manhattanLength()
            self.dragging = False
            if dist < 6:
                self.toggle_popover()
            event.accept()

    def _show_context_menu(self, pos):
        # Save active window before menu steals focus
        self.target_window_id = X11TextBridge.get_active_window_id()

        menu = QMenu(self)
        menu.setStyleSheet("""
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

        fix_action = menu.addAction("✨ Fix Selected Text In-Place")
        fix_action.triggered.connect(self.trigger_instant_in_place_fix)

        formal_action = menu.addAction("👔 Make Formal In-Place")
        formal_action.triggered.connect(lambda: self.trigger_in_place_rewrite("formal"))

        concise_action = menu.addAction("⚡ Make Concise In-Place")
        concise_action.triggered.connect(lambda: self.trigger_in_place_rewrite("concise"))

        confident_action = menu.addAction("🎯 Make Confident In-Place")
        confident_action.triggered.connect(lambda: self.trigger_in_place_rewrite("confident"))

        menu.addSeparator()

        clip_action = menu.addAction("📋 Fix Clipboard Text")
        clip_action.triggered.connect(self._fix_clipboard)

        studio_action = menu.addAction("🌐 Open Grammarly Web Studio")
        studio_action.triggered.connect(self._open_web_studio)

        menu.addSeparator()

        hide_action = menu.addAction("❌ Hide / Quit Grammarly")
        hide_action.triggered.connect(QApplication.instance().quit)

        menu.exec_(pos)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        # Outer glowing glass circle
        gradient = QLinearGradient(0, 0, 54, 54)
        gradient.setColorAt(0.0, QColor(16, 185, 129, 240))  # Emerald green
        gradient.setColorAt(1.0, QColor(6, 182, 212, 240))   # Cyan

        # Drop shadow & background glow
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(11, 15, 25, 230))
        painter.drawEllipse(3, 3, 48, 48)

        # Border ring
        border_pen = QPen(gradient, 2.5)
        painter.setPen(border_pen)
        painter.setBrush(QColor(17, 24, 39, 210))
        painter.drawEllipse(4, 4, 46, 46)

        # G Logo Icon
        painter.setPen(QColor(16, 185, 129))
        font = QFont("Inter", 20, QFont.Bold)
        font.setLetterSpacing(QFont.AbsoluteSpacing, -1)
        painter.setFont(font)
        painter.drawText(QRect(0, 0, 54, 52), Qt.AlignCenter, "G")

        # Badge pill (if issues found)
        if self.issue_count > 0:
            badge_rect = QRect(32, 2, 20, 20)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(239, 68, 68)) # Red
            painter.drawEllipse(badge_rect)

            painter.setPen(QColor(255, 255, 255))
            badge_font = QFont("Inter", 9, QFont.Bold)
            painter.setFont(badge_font)
            cnt_str = str(self.issue_count) if self.issue_count < 10 else "9+"
            painter.drawText(badge_rect, Qt.AlignCenter, cnt_str)
        elif self.current_analysis:
            # Clean checkmark badge
            badge_rect = QRect(34, 4, 16, 16)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(16, 185, 129)) # Green
            painter.drawEllipse(badge_rect)
            painter.setPen(QColor(11, 15, 25))
            badge_font = QFont("Inter", 8, QFont.Bold)
            painter.setFont(badge_font)
            painter.drawText(badge_rect, Qt.AlignCenter, "✓")

    def _on_pulse(self):
        self.pulse_phase = (self.pulse_phase + 1) % 10
        self.update()

    def toggle_popover(self):
        if self.popover and self.popover.isVisible():
            self.popover.hide()
            return

        # Record active window ID before popover opens
        self.target_window_id = X11TextBridge.get_active_window_id()
        selected = X11TextBridge.get_selected_text(self.target_window_id)

        if not selected or not selected.strip():
            # Use clipboard if nothing is highlighted
            selected = X11TextBridge.get_clipboard()

        text_to_analyze = selected if (selected and selected.strip()) else "Type or select text in any app to proofread with Grammarly Local."
        self.current_text = text_to_analyze

        # Analyze in background or directly
        res = self.engine.check(text_to_analyze)
        self._on_analysis_ready(res, self.target_window_id, text_to_analyze)

    def _on_analysis_ready(self, analysis: dict, window_id: str, orig_text: str):
        self.current_analysis = analysis
        self.target_window_id = window_id
        self.current_text = orig_text
        self.issue_count = analysis["counts"]["total"]
        self.update()

        if not self.popover:
            self.popover = GrammarlyPopover(self)

        self.popover.load_analysis(analysis, window_id, orig_text)
        
        # Position popover directly above or to the left of the pill
        pop_x = self.x() - 390
        pop_y = max(40, self.y() - 380)
        self.popover.move(pop_x, pop_y)
        self.popover.show()
        self.popover.raise_()

    def trigger_instant_in_place_fix(self):
        """Grabs active selection, runs fix_all, and pastes back in-place in < 150ms."""
        win_id = X11TextBridge.get_active_window_id()
        text = X11TextBridge.get_selected_text(win_id)
        if not text or not text.strip():
            text = X11TextBridge.get_clipboard()

        if not text or not text.strip():
            return

        fixed = self.engine.fix_all(text)
        if win_id and fixed:
            X11TextBridge.replace_selected_text_in_window(win_id, fixed)
            self.issue_count = 0
            self.update()

    def trigger_in_place_rewrite(self, mode: str = "formal"):
        """Rewrites active selection in specified mode and pastes back in-place."""
        win_id = X11TextBridge.get_active_window_id()
        text = X11TextBridge.get_selected_text(win_id)
        if not text or not text.strip():
            text = X11TextBridge.get_clipboard()

        if not text or not text.strip():
            return

        res = self.engine.rewrite(text, mode=mode)
        rewritten = res.get("rewritten", text)
        if win_id and rewritten:
            X11TextBridge.replace_selected_text_in_window(win_id, rewritten)
            self.issue_count = 0
            self.update()

    def trigger_instant_premium_phrasing(self):
        """Applies the recommended Grammarly Premium fluent phrasing in-place."""
        win_id = X11TextBridge.get_active_window_id()
        text = X11TextBridge.get_selected_text(win_id)
        if not text or not text.strip():
            text = X11TextBridge.get_clipboard()

        if not text or not text.strip():
            return

        res = self.engine.suggest_premium_phrasings(text)
        phrasings = res.get("phrasings", [])
        if phrasings:
            fluent_text = phrasings[0].get("text", "")
            if win_id and fluent_text:
                X11TextBridge.replace_selected_text_in_window(win_id, fluent_text)
                self.issue_count = 0
                self.update()


    def _fix_clipboard(self):
        clip = X11TextBridge.get_clipboard()
        if clip:
            fixed = self.engine.fix_all(clip)
            X11TextBridge.set_clipboard(fixed)
            self.issue_count = 0
            self.update()

    def _open_web_studio(self):
        import webbrowser
        webbrowser.open("http://localhost:8000/grammarly")


class GrammarlyPopover(QWidget):
    """Floating HUD popover card showing live score, issue cards, and 1-click in-place actions."""

    def __init__(self, pill: GrammarlyPill):
        super().__init__()
        self.pill = pill
        self.target_window_id = None
        self.orig_text = ""
        self.analysis = None

        self.setWindowFlags(
            Qt.WindowStaysOnTopHint |
            Qt.FramelessWindowHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(380, 480)

        self._build_ui()

    def _build_ui(self):
        # Outer container with rounded border and dark glass styling
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)

        self.card = QFrame()
        self.card.setStyleSheet("""
            QFrame {
                background: rgba(17, 24, 39, 0.95);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 16px;
            }
        """)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(10)

        # Header bar
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Grammarly Local")
        title.setStyleSheet("font-family: 'Inter'; font-size: 15px; font-weight: 700; color: #f9fafb; border: none;")
        
        self.subtitle = QLabel("0 issues detected")
        self.subtitle.setStyleSheet("font-size: 11px; color: #9ca3af; border: none;")
        title_box.addWidget(title)
        title_box.addWidget(self.subtitle)
        header.addLayout(title_box)

        header.addStretch()

        # Score badge
        self.score_lbl = QLabel("100")
        self.score_lbl.setStyleSheet("""
            background: rgba(16, 185, 129, 0.15);
            color: #10b981;
            border: 1px solid rgba(16, 185, 129, 0.4);
            border-radius: 12px;
            padding: 4px 10px;
            font-weight: 800;
            font-size: 14px;
        """)
        header.addWidget(self.score_lbl)

        # Close button
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(24, 24)
        close_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #9ca3af;
                border: none;
                font-weight: bold;
                border-radius: 12px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.1);
                color: #f9fafb;
            }
        """)
        close_btn.clicked.connect(self.hide)
        header.addWidget(close_btn)

        card_layout.addLayout(header)

        # Action Buttons Row
        actions_row = QHBoxLayout()
        actions_row.setSpacing(6)

        self.fix_all_btn = QPushButton("✨ Fix All In-Place")
        self.fix_all_btn.setStyleSheet("""
            QPushButton {
                background: #10b981;
                color: #0b0f19;
                font-weight: 700;
                font-size: 12px;
                border-radius: 6px;
                padding: 6px 12px;
                border: none;
            }
            QPushButton:hover {
                background: #059669;
            }
        """)
        self.fix_all_btn.clicked.connect(self._on_fix_all_clicked)
        actions_row.addWidget(self.fix_all_btn)

        self.formal_btn = QPushButton("👔 Formal")
        self.formal_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                color: #f9fafb;
                font-size: 11px;
                font-weight: 600;
                border-radius: 6px;
                padding: 6px 8px;
                border: 1px solid rgba(255, 255, 255, 0.1);
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
            }
        """)
        self.formal_btn.clicked.connect(lambda: self._on_rewrite_clicked("formal"))
        actions_row.addWidget(self.formal_btn)

        self.concise_btn = QPushButton("⚡ Concise")
        self.concise_btn.setStyleSheet(self.formal_btn.styleSheet())
        self.concise_btn.clicked.connect(lambda: self._on_rewrite_clicked("concise"))
        actions_row.addWidget(self.concise_btn)

        self.premium_btn = QPushButton("🌟 Premium")
        self.premium_btn.setStyleSheet("""
            QPushButton {
                background: rgba(16, 185, 129, 0.15);
                color: #10b981;
                font-size: 11px;
                font-weight: 700;
                border-radius: 6px;
                padding: 6px 8px;
                border: 1px solid rgba(16, 185, 129, 0.4);
            }
            QPushButton:hover {
                background: rgba(16, 185, 129, 0.28);
            }
        """)
        self.premium_btn.clicked.connect(self._on_premium_clicked)
        actions_row.addWidget(self.premium_btn)

        card_layout.addLayout(actions_row)

        # Scroll area for issue cards
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background: transparent;
            }
            QScrollBar:vertical {
                border: none;
                background: rgba(255, 255, 255, 0.02);
                width: 6px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.15);
                border-radius: 3px;
            }
        """)

        self.issues_widget = QWidget()
        self.issues_layout = QVBoxLayout(self.issues_widget)
        self.issues_layout.setContentsMargins(0, 0, 0, 0)
        self.issues_layout.setSpacing(8)
        self.scroll.setWidget(self.issues_widget)

        card_layout.addWidget(self.scroll, 1)

        # Footer strip
        footer = QHBoxLayout()
        self.footer_lbl = QLabel("100% Local • LanguageTool 6.8")
        self.footer_lbl.setStyleSheet("font-size: 10px; color: #6b7280; border: none;")
        footer.addWidget(self.footer_lbl)
        footer.addStretch()

        studio_link = QPushButton("Open Studio ↗")
        studio_link.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #10b981;
                font-size: 11px;
                font-weight: 600;
                border: none;
            }
            QPushButton:hover {
                text-decoration: underline;
            }
        """)
        studio_link.clicked.connect(self.pill._open_web_studio)
        footer.addWidget(studio_link)

        card_layout.addLayout(footer)

        main_layout.addWidget(self.card)

    def load_analysis(self, analysis: dict, target_window_id: str, orig_text: str):
        self.analysis = analysis
        self.target_window_id = target_window_id
        self.orig_text = orig_text

        score = analysis.get("score", 100)
        self.score_lbl.setText(f"{score}")
        if score >= 85:
            self.score_lbl.setStyleSheet("background: rgba(16, 185, 129, 0.15); color: #10b981; border: 1px solid rgba(16, 185, 129, 0.4); border-radius: 12px; padding: 4px 10px; font-weight: 800;")
        elif score >= 65:
            self.score_lbl.setStyleSheet("background: rgba(245, 158, 11, 0.15); color: #f59e0b; border: 1px solid rgba(245, 158, 11, 0.4); border-radius: 12px; padding: 4px 10px; font-weight: 800;")
        else:
            self.score_lbl.setStyleSheet("background: rgba(239, 68, 68, 0.15); color: #ef4444; border: 1px solid rgba(239, 68, 68, 0.4); border-radius: 12px; padding: 4px 10px; font-weight: 800;")

        counts = analysis.get("counts", {})
        total = counts.get("total", 0)
        self.subtitle.setText(f"{total} issues found")
        self.fix_all_btn.setText(f"✨ Fix All In-Place ({total})")
        self.fix_all_btn.setEnabled(total > 0)

        # Clear existing cards
        while self.issues_layout.count():
            item = self.issues_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        issues = analysis.get("issues", [])
        if not issues:
            clean_box = QLabel("🎉 Clean! No grammar or style issues detected.")
            clean_box.setStyleSheet("color: #9ca3af; font-size: 12px; padding: 24px; text-align: center; border: none;")
            clean_box.setAlignment(Qt.AlignCenter)
            self.issues_layout.addWidget(clean_box)
        else:
            for issue in issues:
                card = self._create_issue_card(issue)
                self.issues_layout.addWidget(card)

        self.issues_layout.addStretch()

    def _create_issue_card(self, issue: dict) -> QFrame:
        card = QFrame()
        cat = issue.get("category", "Grammar")
        border_color = "#ef4444" if cat == "Correctness" else ("#06b6d4" if cat == "Clarity" else "#10b981")

        card.setStyleSheet(f"""
            QFrame {{
                background: rgba(31, 41, 55, 0.6);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-left: 3px solid {border_color};
                border-radius: 8px;
                padding: 8px;
            }}
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)

        # Header badge & diff
        header = QHBoxLayout()
        badge = QLabel(f"{cat} • {issue.get('subcategory', '')}")
        badge.setStyleSheet(f"font-size: 10px; font-weight: bold; color: {border_color}; text-transform: uppercase; border: none;")
        header.addWidget(badge)
        header.addStretch()
        layout.addLayout(header)

        # Diff
        diff_box = QHBoxLayout()
        orig_lbl = QLabel(issue.get("original", ""))
        orig_lbl.setStyleSheet("color: #ef4444; text-decoration: line-through; font-family: 'JetBrains Mono'; font-size: 12px; border: none;")
        diff_box.addWidget(orig_lbl)

        arrow = QLabel("→")
        arrow.setStyleSheet("color: #9ca3af; border: none;")
        diff_box.addWidget(arrow)

        replacements = issue.get("replacements", [])
        top_rep = replacements[0] if replacements else "(remove)"
        rep_btn = QPushButton(top_rep)
        rep_btn.setStyleSheet("""
            QPushButton {
                background: rgba(16, 185, 129, 0.2);
                color: #10b981;
                font-family: 'JetBrains Mono';
                font-weight: bold;
                font-size: 12px;
                border: 1px solid rgba(16, 185, 129, 0.4);
                border-radius: 4px;
                padding: 2px 8px;
            }
            QPushButton:hover {
                background: #10b981;
                color: #0b0f19;
            }
        """)
        rep_btn.clicked.connect(lambda: self._apply_single_fix(issue))
        diff_box.addWidget(rep_btn)
        diff_box.addStretch()
        layout.addLayout(diff_box)

        # Explanation
        msg = QLabel(issue.get("message", ""))
        msg.setStyleSheet("font-size: 11px; color: #9ca3af; border: none;")
        msg.setWordWrap(True)
        layout.addWidget(msg)

        return card

    def _on_fix_all_clicked(self):
        fixed = self.pill.engine.fix_all(self.orig_text)
        if self.target_window_id and fixed:
            X11TextBridge.replace_selected_text_in_window(self.target_window_id, fixed)
        self.hide()
        self.pill.issue_count = 0
        self.pill.update()

    def _on_rewrite_clicked(self, mode: str):
        res = self.pill.engine.rewrite(self.orig_text, mode=mode)
        rewritten = res.get("rewritten", self.orig_text)
        if self.target_window_id and rewritten:
            X11TextBridge.replace_selected_text_in_window(self.target_window_id, rewritten)
        self.hide()
        self.pill.issue_count = 0
        self.pill.update()

    def _apply_single_fix(self, issue: dict):
        start = issue["offset"]
        end = start + issue["length"]
        rep = issue["replacements"][0] if issue.get("replacements") else ""
        fixed = self.orig_text[:start] + rep + self.orig_text[end:]

        if self.target_window_id:
            X11TextBridge.replace_selected_text_in_window(self.target_window_id, fixed)
        
        # Reload with updated text
        new_analysis = self.pill.engine.check(fixed)
        self.load_analysis(new_analysis, self.target_window_id, fixed)

    def _on_premium_clicked(self):
        """Populates popover with Grammarly Premium phrasing suggestions."""
        if not self.orig_text:
            return
        self.subtitle.setText("🌟 Grammarly Premium Phrasings")
        
        # Clear existing cards
        while self.issues_layout.count():
            item = self.issues_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        res = self.pill.engine.suggest_premium_phrasings(self.orig_text)
        phrasings = res.get("phrasings", [])

        for p in phrasings:
            card = self._create_premium_card(p)
            self.issues_layout.addWidget(card)
        self.issues_layout.addStretch()

    def _create_premium_card(self, phrasing: dict) -> QWidget:
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background: rgba(31, 41, 55, 0.85);
                border: 1px solid rgba(16, 185, 129, 0.35);
                border-left: 3px solid #10b981;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        hdr = QHBoxLayout()
        t = QLabel(phrasing.get("title", ""))
        t.setStyleSheet("font-size: 12px; font-weight: bold; color: #10b981; border: none;")
        hdr.addWidget(t)

        badge = QLabel(phrasing.get("badge", ""))
        badge.setStyleSheet("font-size: 10px; color: #38bdf8; background: rgba(56, 189, 248, 0.15); padding: 2px 6px; border-radius: 10px; border: none; font-weight: bold;")
        hdr.addWidget(badge)
        hdr.addStretch()
        layout.addLayout(hdr)

        desc = QLabel(phrasing.get("description", ""))
        desc.setStyleSheet("font-size: 10px; color: #9ca3af; border: none;")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        txt = QLabel(phrasing.get("text", ""))
        txt.setStyleSheet("font-size: 12px; color: #f9fafb; font-family: 'Inter'; border: none; background: rgba(0,0,0,0.25); padding: 6px; border-radius: 4px;")
        txt.setWordWrap(True)
        layout.addWidget(txt)

        apply_btn = QPushButton("✨ Apply Phrasing")
        apply_btn.setStyleSheet("""
            QPushButton {
                background: #10b981;
                color: #0b0f19;
                font-weight: bold;
                font-size: 11px;
                border-radius: 4px;
                padding: 4px 10px;
                border: none;
            }
            QPushButton:hover {
                background: #059669;
            }
        """)
        p_text = phrasing.get("text", "")
        apply_btn.clicked.connect(lambda: self._apply_replacement_text(p_text))
        layout.addWidget(apply_btn)

        return card

    def _apply_replacement_text(self, new_text: str):
        if self.target_window_id and new_text:
            X11TextBridge.replace_selected_text_in_window(self.target_window_id, new_text)
        self.hide()
        self.pill.issue_count = 0
        self.pill.update()
