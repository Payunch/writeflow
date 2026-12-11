from __future__ import annotations

import logging
import sys
import threading
import time
from typing import Any, Optional, Tuple

try:
    import pyatspi
except ImportError as error:
    raise SystemExit(
        "AT-SPI2 Python bindings are missing. Install your distribution's "
        "python3-pyatspi package and run this app with a Python environment "
        "that can access system packages."
    ) from error

import keyring
from PyQt5.QtCore import QObject, QSettings, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import api
from .text import (
    TextSnapshot,
    UnderlineSpan,
    snapshot_from_accessible,
    snapshot_is_current,
    underline_spans_from_issues,
)

logger = logging.getLogger("writeflow_atspi")
KEYRING_SERVICE = "writeflow-ai"
KEYRING_USERNAME = "atspi-access-token"
MIN_REQUEST_INTERVAL = 4.0
DEBOUNCE_MS = 1200


class EventBridge(QObject):
    snapshot_ready = pyqtSignal(object)
    request_ready = pyqtSignal(int, object, object, str)
    status_changed = pyqtSignal(str)


class LoginDialog(QDialog):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle("Sign in to WriteFlow AI")
        self.setModal(True)
        self.token: Optional[str] = None
        self.email = QLineEdit()
        self.email.setPlaceholderText("Email")
        self.password = QLineEdit()
        self.password.setPlaceholderText("Password")
        self.password.setEchoMode(QLineEdit.Password)
        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet("color: #b91c1c")

        form = QFormLayout()
        form.addRow("Email", self.email)
        form.addRow("Password", self.password)
        form.addRow(self.error_label)
        self.sign_in_button = QPushButton("Sign in")
        self.sign_in_button.clicked.connect(self.sign_in)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.sign_in_button)
        layout.addWidget(QLabel("Create an account in the WriteFlow web app first."))

    def sign_in(self) -> None:
        self.sign_in_button.setEnabled(False)
        self.error_label.setText("")
        try:
            result = api.login(self.email.text().strip(), self.password.text())
            self.token = result["access_token"]
            self.accept()
        except (api.APIError, KeyError) as error:
            self.error_label.setText(str(error) or "Sign-in failed")
            self.sign_in_button.setEnabled(True)


class SuggestionCard(QWidget):
    apply_requested = pyqtSignal()
    dismiss_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.Tool | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle("WriteFlow suggestion")
        self.setFixedWidth(420)

        self.suggestion = QLabel()
        self.suggestion.setWordWrap(True)
        self.suggestion.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.suggestion.setStyleSheet("color: #e2e8f0; padding: 8px;")

        apply_button = QPushButton("Apply")
        dismiss_button = QPushButton("Dismiss")
        apply_button.clicked.connect(self.apply_requested.emit)
        dismiss_button.clicked.connect(self.dismiss_requested.emit)

        buttons = QVBoxLayout()
        buttons.addWidget(self.suggestion)
        buttons.addWidget(apply_button)
        buttons.addWidget(dismiss_button)
        self.setLayout(buttons)
        self.setStyleSheet(
            "background: #0f172a; border: 1px solid #334155; border-radius: 8px;"
        )

    def show_suggestion(self, text: str, position: Tuple[int, int]) -> None:
        self.suggestion.setText(text)
        self.adjustSize()
        self.move(*position)
        self.show()
        self.raise_()


class InlineUnderlineOverlay(QWidget):
    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.Tool
            | Qt.WindowStaysOnTopHint
            | Qt.FramelessWindowHint
            | Qt.WindowDoesNotAcceptFocus
            | Qt.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._origin = (0, 0)
        self._spans: list[UnderlineSpan] = []

    @staticmethod
    def _color_for_category(category: str) -> QColor:
        cat = category.lower()
        if cat == "spelling":
            return QColor(244, 63, 94, 235)
        if cat == "clarity":
            return QColor(139, 92, 246, 235)
        if cat == "learned":
            return QColor(16, 185, 129, 235)
        return QColor(59, 130, 246, 235)

    def show_spans(
        self,
        container_bounds: Optional[Tuple[int, int, int, int]],
        spans: list[UnderlineSpan],
    ) -> None:
        if not spans:
            self.clear()
            return
        if container_bounds is None:
            min_x = min(s.x for s in spans)
            min_y = min(s.y for s in spans)
            max_x = max(s.x + s.width for s in spans)
            max_y = max(s.y + s.height for s in spans)
            bx, by, bw, bh = min_x, min_y, max(12, max_x - min_x), max(12, max_y - min_y)
        else:
            bx, by, bw, bh = container_bounds
        self._origin = (bx, by)
        self._spans = list(spans)
        self.setGeometry(bx, by, bw, bh)
        self.show()
        self.raise_()
        self.update()

    def clear(self) -> None:
        self._spans = []
        self.hide()

    def paintEvent(self, event: Any) -> None:
        del event
        if not self._spans:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        ox, oy = self._origin
        for span in self._spans:
            x1 = max(0, span.x - ox)
            x2 = min(self.width(), span.x + span.width - ox)
            if x2 - x1 < 4:
                continue
            y_base = min(self.height() - 3, max(3, span.y + span.height - oy - 1))
            path = QPainterPath()
            up = True
            path.moveTo(x1, y_base - 1.4)
            x = x1 + 3
            while x <= x2:
                path.lineTo(x, y_base + (-1.4 if up else 1.2))
                up = not up
                x += 3
            pen = QPen(self._color_for_category(span.category), 1.6)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            painter.drawPath(path)
        painter.end()


class WriteFlowWatcher:
    def __init__(self, application: QApplication) -> None:
        self.application = application
        self.settings = QSettings("WriteFlow", "AT-SPI Watcher")
        self.bridge = EventBridge()
        self.bridge.snapshot_ready.connect(self.on_snapshot)
        self.bridge.request_ready.connect(self.on_request_complete)
        self.bridge.status_changed.connect(self.set_status)

        self.monitor_enabled = threading.Event()
        self.token: Optional[str] = None
        self.current_snapshot: Optional[TextSnapshot] = None
        self.pending_snapshot: Optional[TextSnapshot] = None
        self.pending_log_id: Optional[int] = None
        self.generation = 0
        self.request_in_flight = False
        self.last_request_at = 0.0

        self.debounce = QTimer()
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(DEBOUNCE_MS)
        self.debounce.timeout.connect(self.request_suggestion)

        self.card = SuggestionCard()
        self.card.apply_requested.connect(self.apply_suggestion)
        self.card.dismiss_requested.connect(self.dismiss_suggestion)
        self.overlay = InlineUnderlineOverlay()
        self.inline_underlines_enabled = True

        self.tray = QSystemTrayIcon(QIcon(self.make_icon()), application)
        menu = QMenu()
        self.enable_action = QAction("Enable writing suggestions", menu)
        self.enable_action.setCheckable(True)
        self.enable_action.toggled.connect(self.set_monitoring)
        self.underline_action = QAction("Show inline underlines", menu)
        self.underline_action.setCheckable(True)
        self.underline_action.setChecked(True)
        self.underline_action.toggled.connect(self.set_inline_underlines)
        login_action = QAction("Sign in", menu)
        login_action.triggered.connect(self.sign_in)
        quit_action = QAction("Quit", menu)
        quit_action.triggered.connect(self.quit)
        menu.addAction(self.enable_action)
        menu.addAction(self.underline_action)
        menu.addAction(login_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("WriteFlow AI — monitoring off")
        self.tray.show()

    @staticmethod
    def make_icon() -> Any:
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setBrush(QColor("#10b981"))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(1, 1, 30, 30)
        painter.setPen(QColor("#052e16"))
        painter.drawText(pixmap.rect(), Qt.AlignCenter, "W")
        painter.end()
        return pixmap

    def start_atspi(self) -> None:
        threading.Thread(target=self.atspi_loop, daemon=True, name="writeflow-atspi").start()

    def atspi_loop(self) -> None:
        try:
            pyatspi.Registry.registerEventListener(
                self.on_atspi_event,
                "object:text-changed:insert",
                "object:text-changed:delete",
            )
            pyatspi.Registry.start()
        except Exception as error:
            logger.error("AT-SPI event loop failed: %s", type(error).__name__)
            self.bridge.status_changed.emit("AT-SPI is unavailable; watcher is off")

    def on_atspi_event(self, event: Any) -> None:
        if not self.monitor_enabled.is_set():
            return
        try:
            snapshot = snapshot_from_accessible(event.source, pyatspi)
        except Exception as error:
            logger.debug("Ignored inaccessible AT-SPI event: %s", type(error).__name__)
            return
        if snapshot is not None:
            self.bridge.snapshot_ready.emit(snapshot)

    def get_token(self) -> Optional[str]:
        if self.token:
            return self.token
        try:
            self.token = keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
        except Exception as error:
            logger.warning("System keyring unavailable: %s", type(error).__name__)
        return self.token

    def sign_in(self) -> bool:
        token = self.get_token()
        if token:
            try:
                api.current_user(token)
                return True
            except api.APIError:
                self.token = None
                try:
                    keyring.delete_password(KEYRING_SERVICE, KEYRING_USERNAME)
                except Exception:
                    pass

        dialog = LoginDialog(None)
        if dialog.exec_() != QDialog.Accepted or not dialog.token:
            return False

        self.token = dialog.token
        try:
            keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME, self.token)
            self.set_status("Signed in; access token stored in the system keyring")
        except Exception as error:
            self.set_status(
                "Signed in for this session only; system keyring unavailable"
            )
            logger.warning("Could not store token in system keyring: %s", type(error).__name__)
        return True

    def set_inline_underlines(self, enabled: bool) -> None:
        self.inline_underlines_enabled = enabled
        if not enabled:
            self.overlay.clear()

    def set_monitoring(self, enabled: bool) -> None:
        if not enabled:
            self.monitor_enabled.clear()
            self.debounce.stop()
            self.generation += 1
            self.current_snapshot = None
            self.overlay.clear()
            self.dismiss_suggestion()
            self.set_status("WriteFlow AI — monitoring off")
            return

        consent = self.settings.value(
            "text_processing_consent_v2", False, type=bool
        )
        if not consent:
            answer = QMessageBox.question(
                None,
                "Enable WriteFlow text suggestions?",
                "While monitoring is enabled, WriteFlow reads accessible editable "
                "text fields after you pause typing. If text is selected, the full "
                "selection (up to 5,000 characters) is sent to the WriteFlow HTTPS "
                "service; otherwise, the current sentence is sent. "
                "Password/protected fields are "
                "ignored. Text is not written to local logs. Corrections are only "
                "inserted after you click Apply. Avoid enabling this in sensitive "
                "apps or fields.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                self.enable_action.setChecked(False)
                return
            self.settings.setValue("text_processing_consent_v2", True)

        if not self.sign_in():
            self.enable_action.setChecked(False)
            return
        self.monitor_enabled.set()
        self.set_status("WriteFlow AI — suggestions enabled")

    def on_snapshot(self, snapshot: TextSnapshot) -> None:
        self.generation += 1
        self.overlay.clear()
        self.dismiss_suggestion()
        self.current_snapshot = snapshot
        self.debounce.start()

    def request_suggestion(self) -> None:
        snapshot = self.current_snapshot
        token = self.get_token()
        if (
            not self.monitor_enabled.is_set()
            or snapshot is None
            or token is None
            or self.request_in_flight
        ):
            return

        delay = MIN_REQUEST_INTERVAL - (time.monotonic() - self.last_request_at)
        if delay > 0:
            self.debounce.start(max(1, int(delay * 1000)))
            return

        if not snapshot_is_current(snapshot, pyatspi):
            return

        self.request_in_flight = True
        self.last_request_at = time.monotonic()
        generation = self.generation
        threading.Thread(
            target=self.check_text,
            args=(generation, snapshot, token),
            daemon=True,
            name="writeflow-check",
        ).start()

    def check_text(self, generation: int, snapshot: TextSnapshot, token: str) -> None:
        try:
            result = api.check_text(token, snapshot.text)
            error = ""
        except api.APIError as exception:
            result = None
            error = str(exception)
        self.bridge.request_ready.emit(generation, snapshot, result, error)

    def on_request_complete(
        self,
        generation: int,
        snapshot: TextSnapshot,
        result: Any,
        error: str,
    ) -> None:
        self.request_in_flight = False
        if generation != self.generation or not self.monitor_enabled.is_set():
            if self.current_snapshot is not None:
                self.debounce.start(250)
            return
        if error:
            self.set_status(f"WriteFlow check failed: {error}")
            return
        if not result or not snapshot_is_current(snapshot, pyatspi):
            return

        corrected = result.get("corrected", "").strip()
        issues = result.get("issues") or []
        if self.inline_underlines_enabled and issues:
            bounds, spans = underline_spans_from_issues(snapshot, issues, pyatspi)
            self.overlay.show_spans(bounds, spans)
        else:
            self.overlay.clear()

        if not corrected or corrected == snapshot.text.strip():
            return

        self.pending_snapshot = snapshot
        self.pending_log_id = result.get("log_id")
        self.card.show_suggestion(corrected, self.popup_position(snapshot.accessible))

    @staticmethod
    def popup_position(accessible: Any) -> Tuple[int, int]:
        try:
            component = accessible.queryComponent()
            rect = component.getExtents(pyatspi.DESKTOP_COORDS)
            x = rect.x
            y = rect.y + rect.height
        except Exception:
            geometry = QApplication.primaryScreen().availableGeometry()
            x = geometry.right() - 440
            y = geometry.bottom() - 180

        screen = QApplication.primaryScreen().availableGeometry()
        x = max(screen.left(), min(x, screen.right() - 420))
        y = max(screen.top(), min(y, screen.bottom() - 180))
        return x, y

    def apply_suggestion(self) -> None:
        snapshot = self.pending_snapshot
        if snapshot is None or not snapshot_is_current(snapshot, pyatspi):
            self.dismiss_suggestion(send_rejection=False)
            self.set_status("Text changed; run the check again")
            return

        corrected = self.card.suggestion.text()
        try:
            editable = snapshot.accessible.queryEditableText()
            editable.deleteText(snapshot.start, snapshot.end)
            editable.insertText(snapshot.start, corrected, len(corrected))
        except Exception as error:
            self.dismiss_suggestion(send_rejection=False)
            self.set_status(f"Could not replace text: {type(error).__name__}")
            return

        self.send_feedback_async(accepted=True)
        self.pending_snapshot = None
        self.overlay.clear()
        self.card.hide()
        self.set_status("Suggestion applied")

    def dismiss_suggestion(self, send_rejection: bool = True) -> None:
        if send_rejection:
            self.send_feedback_async(accepted=False)
        self.pending_snapshot = None
        self.pending_log_id = None
        self.overlay.clear()
        self.card.hide()

    def send_feedback_async(self, accepted: bool) -> None:
        token = self.get_token()
        log_id = self.pending_log_id
        if token is None or not log_id:
            return

        def send() -> None:
            try:
                api.send_feedback(token, int(log_id), accepted)
            except api.APIError as error:
                logger.warning("Could not submit feedback: %s", str(error))

        threading.Thread(target=send, daemon=True, name="writeflow-feedback").start()
        self.pending_log_id = None

    def set_status(self, text: str) -> None:
        self.tray.setToolTip(text[:120])

    def quit(self) -> None:
        self.monitor_enabled.clear()
        self.debounce.stop()
        self.overlay.close()
        self.card.close()
        try:
            pyatspi.Registry.stop()
        except Exception:
            pass
        self.application.quit()


def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    application = QApplication(sys.argv)
    application.setQuitOnLastWindowClosed(False)
    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(
            None,
            "WriteFlow AI",
            "No system tray is available. Start this app from a desktop session "
            "with a system tray.",
        )
        return 1

    watcher = WriteFlowWatcher(application)
    watcher.start_atspi()
    application.aboutToQuit.connect(watcher.quit)
    return application.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
