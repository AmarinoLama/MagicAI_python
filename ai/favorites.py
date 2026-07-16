"""Gestión de cartas favoritas."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from config.settings import FAVORITES_FILE


class FavoritesManager:
    """Administra las cartas marcadas como favoritas."""

    def __init__(self) -> None:
        self._favorites: list[dict[str, Any]] = []
        self._load()

    @property
    def favorites(self) -> list[dict[str, Any]]:
        return list(self._favorites)

    def add(
        self,
        card_name: str,
        image_url: str = "",
        card_url: str = "",
        set_name: str = "",
        notes: str = "",
    ) -> bool:
        """Añade una carta a favoritos. Devuelve False si ya existía."""
        if self.is_favorite(card_name):
            return False

        entry = {
            "card_name": card_name,
            "image_url": image_url,
            "card_url": card_url,
            "set_name": set_name,
            "notes": notes,
            "date_added": datetime.now(timezone.utc).isoformat(),
        }
        self._favorites.append(entry)
        self._save()
        return True

    def remove(self, card_name: str) -> bool:
        """Elimina una carta de favoritos. Devuelve False si no existía."""
        before = len(self._favorites)
        self._favorites = [
            f for f in self._favorites if f["card_name"] != card_name
        ]
        if len(self._favorites) < before:
            self._save()
            return True
        return False

    def toggle(self, card_name: str, **kwargs: str) -> bool:
        """Alterna favorito. Devuelve True si quedó como favorito."""
        if self.is_favorite(card_name):
            self.remove(card_name)
            return False
        else:
            self.add(card_name, **kwargs)
            return True

    def is_favorite(self, card_name: str) -> bool:
        return any(f["card_name"] == card_name for f in self._favorites)

    def get(self, card_name: str) -> dict[str, Any] | None:
        for f in self._favorites:
            if f["card_name"] == card_name:
                return f
        return None

    def clear(self) -> None:
        self._favorites.clear()
        self._save()

    def _save(self) -> None:
        try:
            FAVORITES_FILE.write_text(
                json.dumps(self._favorites, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _load(self) -> None:
        if not FAVORITES_FILE.exists():
            return
        try:
            data = json.loads(FAVORITES_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._favorites = data
        except (json.JSONDecodeError, OSError):
            self._favorites = []
