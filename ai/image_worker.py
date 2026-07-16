"""Descarga de imágenes de cartas en segundo plano."""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path

import httpx
from PyQt6.QtCore import QThread, pyqtSignal

from config.settings import IMAGE_CACHE_DIR, IMAGE_DOWNLOAD_TIMEOUT


class ImageDownloader(QThread):
    """Descarga una imagen y emite (url, base64_str | None)."""

    finished = pyqtSignal(str, object)

    def __init__(self, url: str, parent=None) -> None:
        super().__init__(parent)
        self._url = url

    def run(self) -> None:
        b64 = download_image_base64(self._url)
        self.finished.emit(self._url, b64)


class BatchImageLoader(QThread):
    """Descarga varias imágenes en paralelo y emite la lista completa."""

    finished = pyqtSignal(dict)  # {url: base64_str | None}

    def __init__(self, urls: list[str], parent=None) -> None:
        super().__init__(parent)
        self._urls = urls

    def run(self) -> None:
        results: dict[str, str | None] = {}
        # Descarga secuencial con una sola conexión reutilizada
        try:
            with httpx.Client(
                timeout=IMAGE_DOWNLOAD_TIMEOUT, follow_redirects=True
            ) as client:
                for url in self._urls:
                    results[url] = _fetch_base64(client, url)
        except Exception:
            for url in self._urls:
                results.setdefault(url, None)
        self.finished.emit(results)


def _cache_path(url: str) -> Path:
    h = hashlib.md5(url.encode()).hexdigest()
    return IMAGE_CACHE_DIR / f"{h}.png"


def _fetch_base64(client: httpx.Client, url: str) -> str | None:
    """Descarga una imagen y devuelve su base64. Usa caché local."""
    cache = _cache_path(url)

    if cache.exists():
        data = cache.read_bytes()
    else:
        try:
            r = client.get(url, headers={"User-Agent": "MagicAI/2.0"})
            r.raise_for_status()
            data = r.content
        except Exception:
            return None

        if not data:
            return None

        try:
            cache.write_bytes(data)
        except OSError:
            pass

    # Detectar content type desde los bytes
    mime = "image/png"
    if data[:3] == b"\xff\xd8\xff":
        mime = "image/jpeg"
    elif data[:4] == b"\x89PNG":
        mime = "image/png"
    elif data[:4] == b"GIF8":
        mime = "image/gif"
    elif data[:4] == b"RIFF":
        mime = "image/webp"

    b64 = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{b64}"


def download_image_base64(url: str) -> str | None:
    """Descarga una imagen y devuelve data URI con base64."""
    try:
        with httpx.Client(timeout=IMAGE_DOWNLOAD_TIMEOUT, follow_redirects=True) as c:
            return _fetch_base64(c, url)
    except Exception:
        return None
