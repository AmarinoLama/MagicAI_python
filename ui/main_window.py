"""Ventana principal de MagicAI."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal, Qt
from PyQt6.QtGui import QKeyEvent, QFont
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ai.client import AIClient, AIClientError
from config.settings import HISTORY_FILE, WINDOW_HEIGHT, WINDOW_WIDTH


class ChatInput(QTextEdit):
    """QTextEdit que envía con Enter y permite Shift+Enter para nueva línea."""

    submitted = pyqtSignal()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                super().keyPressEvent(event)
            else:
                self.submitted.emit()
        else:
            super().keyPressEvent(event)


# ════════════════════════════════════════════════════════════
#  Worker – ejecuta la llamada a la API en un hilo aparte
# ════════════════════════════════════════════════════════════
class ChatWorker(QThread):
    """Hilo que realiza la petición HTTP sin bloquear la UI."""

    response_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(
        self,
        client: AIClient,
        messages: list[dict[str, str]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._client = client
        self._messages = messages

    def run(self) -> None:
        try:
            reply = self._client.chat(self._messages)
            self.response_ready.emit(reply)
        except AIClientError as exc:
            self.error_occurred.emit(str(exc))


# ════════════════════════════════════════════════════════════
#  Ventana principal
# ════════════════════════════════════════════════════════════
class MainWindow(QMainWindow):
    """Interfaz estilo chatbot con historial滚动 y envío asíncrono."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("MagicAI – Asistente de Magic: The Gathering")
        self.setMinimumSize(WINDOW_WIDTH, WINDOW_HEIGHT)

        self._client = AIClient()
        self._conversation: list[dict[str, str]] = []
        self._worker: ChatWorker | None = None

        self._load_history()
        self._build_ui()
        self._render_history()

    # ── Construcción de la UI ──────────────────────────────
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- Scroll area de mensajes ---
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self._messages_container = QWidget()
        self._messages_layout = QVBoxLayout(self._messages_container)
        self._messages_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._messages_layout.setContentsMargins(12, 12, 12, 12)
        self._messages_layout.setSpacing(8)

        self._scroll.setWidget(self._messages_container)
        root_layout.addWidget(self._scroll, stretch=1)

        # --- Barra de entrada inferior ---
        input_bar = QWidget()
        input_bar.setObjectName("inputBar")
        input_bar.setFixedHeight(90)
        bar_layout = QHBoxLayout(input_bar)
        bar_layout.setContentsMargins(16, 12, 16, 12)
        bar_layout.setSpacing(10)

        self._clear_btn = QPushButton("Limpiar")
        self._clear_btn.setObjectName("clearButton")
        self._clear_btn.setFixedWidth(90)
        self._clear_btn.clicked.connect(self._clear_conversation)
        bar_layout.addWidget(self._clear_btn)

        self._input = ChatInput()
        self._input.setObjectName("inputBox")
        self._input.setPlaceholderText("Escribe tu pregunta sobre Magic: The Gathering…")
        self._input.setAcceptRichText(False)
        self._input.setFont(QFont("Segoe UI", 13))
        self._input.submitted.connect(self._on_send)
        bar_layout.addWidget(self._input, stretch=1)

        self._send_btn = QPushButton("Enviar")
        self._send_btn.setObjectName("sendButton")
        self._send_btn.setFixedWidth(100)
        self._send_btn.clicked.connect(self._on_send)
        bar_layout.addWidget(self._send_btn)

        root_layout.addWidget(input_bar)

    # ── Renderizado de mensajes ─────────────────────────────
    def _add_message_bubble(self, role: str, text: str) -> None:
        frame = QFrame()
        frame.setObjectName("messageUser" if role == "user" else "messageAssistant")

        v = QVBoxLayout(frame)
        v.setContentsMargins(14, 10, 14, 10)
        v.setSpacing(4)

        role_lbl = QLabel("Tú" if role == "user" else "Arcanum")
        role_lbl.setObjectName("roleLabel")
        role_lbl.setObjectName(
            "roleLabelUser" if role == "user" else "roleLabelAssistant"
        )
        role_lbl.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        v.addWidget(role_lbl)

        content_lbl = QLabel(text)
        content_lbl.setObjectName("messageLabel")
        content_lbl.setWordWrap(True)
        content_lbl.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        v.addWidget(content_lbl)

        # Centrar según el rol
        wrapper = QHBoxLayout()
        wrapper.setContentsMargins(0, 0, 0, 0)
        if role == "user":
            wrapper.addStretch()
            wrapper.addWidget(frame, stretch=1)
        else:
            wrapper.addWidget(frame, stretch=1)
            wrapper.addStretch()

        wrapper_widget = QWidget()
        wrapper_widget.setLayout(wrapper)
        self._messages_layout.addWidget(wrapper_widget)

    def _render_history(self) -> None:
        for msg in self._conversation:
            self._add_message_bubble(msg["role"], msg["content"])
        self._scroll_to_bottom()

    def _scroll_to_bottom(self) -> None:
        sb = self._scroll.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ── Indicador de escritura ──────────────────────────────
    def _show_typing(self) -> None:
        self._typing_lbl = QLabel("Arcanum está escribiendo…")
        self._typing_lbl.setObjectName("typingIndicator")
        self._messages_layout.addWidget(self._typing_lbl)
        self._scroll_to_bottom()

    def _hide_typing(self) -> None:
        if hasattr(self, "_typing_lbl") and self._typing_lbl is not None:
            self._typing_lbl.setParent(None)
            self._typing_lbl.deleteLater()
            self._typing_lbl = None  # type: ignore[assignment]

    # ── Envío de mensajes ───────────────────────────────────
    def _on_send(self) -> None:
        text = self._input.toPlainText().strip()
        if not text or self._worker is not None:
            return

        self._input.clear()
        self._conversation.append({"role": "user", "content": text})
        self._add_message_bubble("user", text)
        self._show_typing()
        self._set_inputs_enabled(False)

        self._worker = ChatWorker(self._client, self._conversation, self)
        self._worker.response_ready.connect(self._on_response)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.start()

    def _on_response(self, reply: str) -> None:
        self._hide_typing()
        self._conversation.append({"role": "assistant", "content": reply})
        self._add_message_bubble("assistant", reply)
        self._save_history()
        self._set_inputs_enabled(True)
        self._worker = None

    def _on_error(self, msg: str) -> None:
        self._hide_typing()
        self._add_message_bubble("assistant", f"[Error] {msg}")
        self._set_inputs_enabled(True)
        self._worker = None

    # ── Limpiar conversación ────────────────────────────────
    def _clear_conversation(self) -> None:
        if self._worker is not None:
            return
        self._conversation.clear()
        # Eliminar todos los widgets de mensajes
        while self._messages_layout.count():
            item = self._messages_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._save_history()

    # ── Habilitar / deshabilitar inputs ─────────────────────
    def _set_inputs_enabled(self, enabled: bool) -> None:
        self._input.setEnabled(enabled)
        self._send_btn.setEnabled(enabled)
        self._clear_btn.setEnabled(enabled)

    # ── Persistencia en JSON ────────────────────────────────
    def _save_history(self) -> None:
        try:
            HISTORY_FILE.write_text(
                json.dumps(self._conversation, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass  # silenciar errores de escritura

    def _load_history(self) -> None:
        if not HISTORY_FILE.exists():
            return
        try:
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._conversation = data
        except (json.JSONDecodeError, OSError):
            self._conversation = []
