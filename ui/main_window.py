"""Ventana principal de MagicAI."""

from __future__ import annotations

import json
import re
import html as html_mod
from typing import Any

from PyQt6.QtCore import QThread, QTimer, pyqtSignal, Qt, QSize
from PyQt6.QtGui import QKeyEvent, QFont, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ai.client import AIClient, AIClientError
from ai.favorites import FavoritesManager
from config.settings import (
    HISTORY_FILE,
    IMAGE_MAX_HEIGHT,
    IMAGE_MAX_WIDTH,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)

_IMG_MD_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
_SCRYFALL_RE = re.compile(r"(https?://api\.scryfall\.com/cards/[^\s)>\"]+)")
_URL_IMG_RE = re.compile(
    r"(https?://[^\s)>\"]+\.(?:jpg|jpeg|png|gif|webp)(?:\?[^\s)>\"]*)?)",
    re.IGNORECASE,
)


def _find_all_image_urls(text: str) -> list[str]:
    seen: set[str] = set()
    urls: list[str] = []
    for pattern in (_IMG_MD_RE, _SCRYFALL_RE, _URL_IMG_RE):
        for m in pattern.finditer(text):
            u = m.group(2) if m.lastindex and m.lastindex >= 2 else m.group(1)
            if u not in seen:
                seen.add(u)
                urls.append(u)
    return urls


def _strip_images_from_md(text: str) -> str:
    """Elimina URLs de imagen sueltas del markdown para renderizar texto limpio."""
    text = _SCRYFALL_RE.sub("", text)
    text = _URL_IMG_RE.sub("", text)
    return text


def _inline_md(text: str, image_map: dict[str, str] | None = None) -> str:
    text = re.sub(r"`([^`]+)`", r'<code style="background:#0a0a1a; padding:2px 5px; border-radius:3px; color:#7ec8e3;">\1</code>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"__(.+?)__", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", text)
    text = re.sub(r"~~(.+?)~~", r"<s>\1</s>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" style="color:#7ec8e3;">\1</a>', text)
    return text


def _md_to_html(text: str) -> str:
    lines = text.split("\n")
    out: list[str] = []
    in_code = False
    in_table = False
    header_done = False

    for line in lines:
        s = line.strip()

        if s.startswith("```"):
            if in_code:
                out.append("</pre>")
                in_code = False
            else:
                out.append('<pre style="background:#0a0a1a; padding:10px; border-radius:6px; color:#7ec8e3;">')
                in_code = True
            continue

        if in_code:
            out.append(html_mod.escape(line))
            continue

        if "|" in s and s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(set(c.strip()) <= {"-", ":", " "} for c in cells):
                continue
            if not in_table:
                out.append('<table style="border-collapse:collapse; margin:6px 0; width:100%;">')
                in_table = True
                header_done = False
            tag = "th" if not header_done else "td"
            row = "<tr>"
            for cell in cells:
                st = ' style="border:1px solid #2a2a4a; padding:6px 10px; text-align:left; background:#16213e; color:#7ec8e3;"' if not header_done else ' style="border:1px solid #2a2a4a; padding:6px 10px;"'
                row += "<" + tag + st + ">" + _inline_md(cell) + "</" + tag + ">"
            row += "</tr>"
            out.append(row)
            if not header_done:
                header_done = True
            continue
        elif in_table:
            out.append("</table>")
            in_table = False
            header_done = False

        if s.startswith("### "):
            out.append('<h4 style="color:#a0d2db; margin:8px 0 4px;">' + _inline_md(s[4:]) + "</h4>")
        elif s.startswith("## "):
            out.append('<h3 style="color:#7ec8e3; margin:10px 0 4px;">' + _inline_md(s[3:]) + "</h3>")
        elif s.startswith("# "):
            out.append('<h2 style="color:#e94560; margin:12px 0 6px;">' + _inline_md(s[2:]) + "</h2>")
        elif s in ("---", "***", "___"):
            out.append('<hr style="border:none; border-top:1px solid #2a2a4a; margin:8px 0;">')
        elif s.startswith("- ") or s.startswith("* "):
            out.append('<div style="margin:2px 0 2px 16px;">&bull; ' + _inline_md(s[2:]) + "</div>")
        elif re.match(r"^\d+[\.\)]\s+", s):
            m = re.match(r"^(\d+)[\.\)]\s+(.+)", s)
            out.append('<div style="margin:2px 0 2px 16px;">' + m.group(1) + ". " + _inline_md(m.group(2)) + "</div>")
        elif s.startswith("> "):
            out.append('<div style="border-left:3px solid #e94560; padding:4px 10px; color:#a0a0b0; margin:4px 0;">' + _inline_md(s[2:]) + "</div>")
        elif not s:
            out.append("<br>")
        else:
            out.append('<div style="margin:2px 0;">' + _inline_md(s) + "</div>")

    if in_table:
        out.append("</table>")
    if in_code:
        out.append("</pre>")
    return "\n".join(out)


class SpinnerWidget(QFrame):
    FRAMES = ["O....", ".O...", "..O..", "...O.", "....O", "...O.", "..O..", ".O..."]

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("typingIndicator")
        self._idx = 0
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        self._lbl = QLabel("Arcanum esta pensando...")
        self._lbl.setObjectName("typingLabel")
        self._lbl.setFont(QFont("Segoe UI", 12))
        layout.addWidget(self._lbl)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        self._timer.start(250)

    def _advance(self) -> None:
        self._idx += 1
        pattern = self.FRAMES[self._idx % len(self.FRAMES)]
        self._lbl.setText(pattern + "  Arcanum esta pensando...")

    def stop(self) -> None:
        self._timer.stop()


class ChatInput(QTextEdit):
    submitted = pyqtSignal()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                super().keyPressEvent(event)
            else:
                self.submitted.emit()
        else:
            super().keyPressEvent(event)


class ChatWorker(QThread):
    response_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, client: AIClient, messages: list[dict[str, str]], parent=None) -> None:
        super().__init__(parent)
        self._client = client
        self._messages = messages

    def run(self) -> None:
        try:
            reply = self._client.chat(self._messages)
            self.response_ready.emit(reply)
        except AIClientError as exc:
            self.error_occurred.emit(str(exc))


class _ImageLabel(QLabel):
    """Descarga una imagen de una URL y la muestra como QLabel con QPixmap."""

    def __init__(self, url: str, parent=None) -> None:
        super().__init__(parent)
        self._url = url
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background:transparent; border:2px solid #2a2a4a; border-radius:8px;")
        self.setText("Cargando imagen...")
        self.setWordWrap(True)
        self.setMinimumHeight(60)
        self.setMaximumHeight(IMAGE_MAX_HEIGHT + 20)
        self._thread: QThread | None = None
        self._start_download()

    def _start_download(self) -> None:
        self._thread = _ImageDownloader(self._url, self)
        self._thread.finished_with_pixmap.connect(self._on_image)
        self._thread.finished_with_error.connect(self._on_error)
        self._thread.start()

    def _on_image(self, pm: QPixmap) -> None:
        scaled = pm.scaled(
            QSize(IMAGE_MAX_WIDTH, IMAGE_MAX_HEIGHT),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setPixmap(scaled)
        self.setMinimumHeight(scaled.height() + 8)
        self.setMaximumHeight(scaled.height() + 8)

    def _on_error(self) -> None:
        self.setText("[No se pudo cargar la imagen]")


class _ImageDownloader(QThread):
    finished_with_pixmap = pyqtSignal(object)
    finished_with_error = pyqtSignal()

    def __init__(self, url: str, parent=None) -> None:
        super().__init__(parent)
        self._url = url

    def run(self) -> None:
        import httpx
        try:
            with httpx.Client(timeout=15.0, follow_redirects=True) as c:
                r = c.get(self._url)
                r.raise_for_status()
                ct = r.headers.get("content-type", "")
                if "json" in ct:
                    data = r.json()
                    img_url = (data.get("image_uris") or {}).get("normal") or (data.get("card_faces", [{}])[0].get("image_uris", {}).get("normal"))
                    if not img_url:
                        self.finished_with_error.emit()
                        return
                    r2 = c.get(img_url)
                    r2.raise_for_status()
                    img_data = r2.content
                else:
                    img_data = r.content
                pm = QPixmap()
                pm.loadFromData(img_data)
                if pm.isNull():
                    self.finished_with_error.emit()
                else:
                    self.finished_with_pixmap.emit(pm)
        except Exception:
            self.finished_with_error.emit()


class _FavoriteWidget(QFrame):
    removed = pyqtSignal(str)

    def __init__(self, data: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("favoriteCard")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(8)
        name_lbl = QLabel(data.get("card_name", "???"))
        name_lbl.setObjectName("favName")
        name_lbl.setWordWrap(True)
        layout.addWidget(name_lbl, stretch=1)
        remove_btn = QPushButton("X")
        remove_btn.setObjectName("favRemoveBtn")
        remove_btn.setFixedSize(24, 24)
        remove_btn.clicked.connect(lambda: self.removed.emit(data["card_name"]))
        layout.addWidget(remove_btn)


class MainWindow(QMainWindow):

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("MagicAI - Asistente de Magic: The Gathering")
        self.setMinimumSize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self._client = AIClient()
        self._favorites = FavoritesManager()
        self._conversation: list[dict[str, str]] = []
        self._worker: ChatWorker | None = None
        self._spinner: SpinnerWidget | None = None
        self._image_loaders: list[_ImageLabel] = []
        self._load_history()
        self._build_ui()
        self._render_history()
        self._refresh_favorites_panel()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self._splitter = QSplitter(Qt.Orientation.Horizontal)

        chat_w = QWidget()
        chat_l = QVBoxLayout(chat_w)
        chat_l.setContentsMargins(0, 0, 0, 0)
        chat_l.setSpacing(0)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._msg_container = QWidget()
        self._msg_layout = QVBoxLayout(self._msg_container)
        self._msg_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._msg_layout.setContentsMargins(12, 12, 12, 12)
        self._msg_layout.setSpacing(8)
        self._scroll.setWidget(self._msg_container)
        chat_l.addWidget(self._scroll, stretch=1)

        bar = QWidget()
        bar.setObjectName("inputBar")
        bar.setFixedHeight(90)
        bar_l = QHBoxLayout(bar)
        bar_l.setContentsMargins(16, 12, 16, 12)
        bar_l.setSpacing(10)
        self._clear_btn = QPushButton("Limpiar")
        self._clear_btn.setObjectName("clearButton")
        self._clear_btn.setFixedWidth(90)
        self._clear_btn.clicked.connect(self._clear_conversation)
        bar_l.addWidget(self._clear_btn)
        self._input = ChatInput()
        self._input.setObjectName("inputBox")
        self._input.setPlaceholderText("Escribe tu pregunta sobre Magic: The Gathering...")
        self._input.setAcceptRichText(False)
        self._input.setFont(QFont("Segoe UI", 13))
        self._input.submitted.connect(self._on_send)
        bar_l.addWidget(self._input, stretch=1)
        self._send_btn = QPushButton("Enviar")
        self._send_btn.setObjectName("sendButton")
        self._send_btn.setFixedWidth(100)
        self._send_btn.clicked.connect(self._on_send)
        bar_l.addWidget(self._send_btn)
        chat_l.addWidget(bar)
        self._splitter.addWidget(chat_w)

        fav_w = QWidget()
        fav_w.setObjectName("favoritesPanel")
        fav_l = QVBoxLayout(fav_w)
        fav_l.setContentsMargins(0, 0, 0, 0)
        fav_l.setSpacing(0)
        fav_hdr = QWidget()
        fav_hdr.setObjectName("favHeader")
        fav_hdr_l = QHBoxLayout(fav_hdr)
        fav_hdr_l.setContentsMargins(14, 12, 14, 12)
        title = QLabel("Favoritos")
        title.setObjectName("favTitle")
        title.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        fav_hdr_l.addWidget(title)
        fav_hdr_l.addStretch()
        self._fav_count = QLabel("0")
        self._fav_count.setObjectName("favCount")
        fav_hdr_l.addWidget(self._fav_count)
        fav_l.addWidget(fav_hdr)
        self._fav_scroll = QScrollArea()
        self._fav_scroll.setWidgetResizable(True)
        self._fav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._fav_container = QWidget()
        self._fav_list_l = QVBoxLayout(self._fav_container)
        self._fav_list_l.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._fav_list_l.setContentsMargins(8, 8, 8, 8)
        self._fav_list_l.setSpacing(4)
        self._fav_scroll.setWidget(self._fav_container)
        fav_l.addWidget(self._fav_scroll, stretch=1)
        clear_fav = QPushButton("Limpiar favoritos")
        clear_fav.setObjectName("clearFavButton")
        clear_fav.clicked.connect(self._clear_favorites)
        fav_l.addWidget(clear_fav)
        self._splitter.addWidget(fav_w)
        self._splitter.setSizes([750, 300])
        self._splitter.setStretchFactor(0, 3)
        self._splitter.setStretchFactor(1, 1)
        root.addWidget(self._splitter)

    def _add_message_bubble(self, role: str, text: str) -> None:
        frame = QFrame()
        frame.setObjectName("messageUser" if role == "user" else "messageAssistant")
        v = QVBoxLayout(frame)
        v.setContentsMargins(14, 10, 14, 10)
        v.setSpacing(4)
        role_lbl = QLabel("Tu" if role == "user" else "Arcanum")
        role_lbl.setObjectName("roleLabelUser" if role == "user" else "roleLabelAssistant")
        role_lbl.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        v.addWidget(role_lbl)

        if role == "user":
            content = QLabel(text)
            content.setObjectName("messageLabel")
            content.setWordWrap(True)
            content.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            v.addWidget(content)
        else:
            img_urls = _find_all_image_urls(text)
            clean_text = _strip_images_from_md(text).strip()
            if clean_text:
                content = QLabel()
                content.setObjectName("messageBrowser")
                content.setWordWrap(True)
                content.setTextFormat(Qt.TextFormat.RichText)
                content.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.LinksAccessibleByMouse)
                content.setOpenExternalLinks(True)
                content.setText(_md_to_html(clean_text))
                v.addWidget(content)
            for url in img_urls:
                img_lbl = _ImageLabel(url, self)
                v.addWidget(img_lbl)
                self._image_loaders.append(img_lbl)
            if not clean_text and not img_urls:
                content = QLabel(text)
                content.setObjectName("messageBrowser")
                content.setWordWrap(True)
                content.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                v.addWidget(content)

        wrapper = QHBoxLayout()
        wrapper.setContentsMargins(0, 0, 0, 0)
        if role == "user":
            wrapper.addStretch()
            wrapper.addWidget(frame, stretch=1)
        else:
            wrapper.addWidget(frame, stretch=1)
            wrapper.addStretch()
        w = QWidget()
        w.setLayout(wrapper)
        self._msg_layout.addWidget(w)
        QTimer.singleShot(50, self._scroll_to_bottom)

    def _render_history(self) -> None:
        for msg in self._conversation:
            self._add_message_bubble(msg["role"], msg["content"])
        self._scroll_to_bottom()

    def _scroll_to_bottom(self) -> None:
        sb = self._scroll.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _show_spinner(self) -> None:
        self._spinner = SpinnerWidget()
        self._msg_layout.addWidget(self._spinner)
        self._scroll_to_bottom()

    def _hide_spinner(self) -> None:
        if self._spinner is not None:
            self._spinner.stop()
            self._spinner.setParent(None)
            self._spinner.deleteLater()
            self._spinner = None

    def _on_send(self) -> None:
        text = self._input.toPlainText().strip()
        if not text or self._worker is not None:
            return
        self._input.clear()
        self._conversation.append({"role": "user", "content": text})
        self._add_message_bubble("user", text)
        self._show_spinner()
        self._set_inputs_enabled(False)
        self._worker = ChatWorker(self._client, self._conversation, self)
        self._worker.response_ready.connect(self._on_response)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.start()

    def _on_response(self, reply: str) -> None:
        self._hide_spinner()
        self._conversation.append({"role": "assistant", "content": reply})
        self._add_message_bubble("assistant", reply)
        self._save_history()
        self._set_inputs_enabled(True)
        self._worker = None

    def _on_error(self, msg: str) -> None:
        self._hide_spinner()
        self._add_message_bubble("assistant", "[Error] " + msg)
        self._set_inputs_enabled(True)
        self._worker = None

    def _prompt_save_favorite(self, text: str) -> None:
        card_names = re.findall(r"\*\*([^*]+)\*\*", text)
        img_urls = _find_all_image_urls(text)
        if not card_names:
            return
        card_name = card_names[0]
        image_url = img_urls[0] if img_urls else ""
        if self._favorites.add(card_name, image_url=image_url):
            self._refresh_favorites_panel()
            self._add_message_bubble("assistant", card_name + " guardada en favoritos.")
        else:
            self._add_message_bubble("assistant", card_name + " ya esta en favoritos.")

    def _refresh_favorites_panel(self) -> None:
        while self._fav_list_l.count():
            item = self._fav_list_l.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        favs = self._favorites.favorites
        self._fav_count.setText(str(len(favs)))
        if not favs:
            lbl = QLabel("No hay favoritos aun.\nGuarda cartas desde el chat.")
            lbl.setObjectName("favEmpty")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setWordWrap(True)
            self._fav_list_l.addWidget(lbl)
            return
        for fav in reversed(favs):
            w = _FavoriteWidget(fav)
            w.removed.connect(self._on_remove_favorite)
            self._fav_list_l.addWidget(w)

    def _on_remove_favorite(self, name: str) -> None:
        self._favorites.remove(name)
        self._refresh_favorites_panel()

    def _clear_favorites(self) -> None:
        self._favorites.clear()
        self._refresh_favorites_panel()

    def _clear_conversation(self) -> None:
        if self._worker is not None:
            return
        self._conversation.clear()
        while self._msg_layout.count():
            item = self._msg_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._save_history()

    def _set_inputs_enabled(self, enabled: bool) -> None:
        self._input.setEnabled(enabled)
        self._send_btn.setEnabled(enabled)
        self._clear_btn.setEnabled(enabled)

    def _save_history(self) -> None:
        try:
            HISTORY_FILE.write_text(
                json.dumps(self._conversation, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _load_history(self) -> None:
        if not HISTORY_FILE.exists():
            return
        try:
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._conversation = data
        except (json.JSONDecodeError, OSError):
            self._conversation = []

    def closeEvent(self, event) -> None:
        for loader in self._image_loaders:
            if hasattr(loader, "_thread") and loader._thread is not None:
                loader._thread.quit()
                loader._thread.wait(1000)
        self._client.close()
        super().closeEvent(event)
