"""Cliente HTTP para la API local de OpenCode (opencode serve)."""

from __future__ import annotations

import re
import urllib.parse
from typing import Any

import httpx

from config.settings import OPENCODE_HOST, OPENCODE_PORT
from ai.prompts import SYSTEM_PROMPT


class AIClientError(Exception):
    """Error genérico del cliente de IA."""


# Regex para nombres de cartas en negrita: **Nombre de la Carta**
_BOLD_CARD_RE = re.compile(r"\*\*([^*]+)\*\*")
# Regex para imágenes ya existentes en la respuesta
_IMG_URL_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")


class AIClient:
    """Cliente que se comunica con el servidor local de OpenCode.
    
    Usa httpx.Client persistente para reutilizar conexiones TCP
    y reducir latencia en llamadas sucesivas.
    """

    def __init__(self) -> None:
        self._base = f"http://{OPENCODE_HOST}:{OPENCODE_PORT}"
        self._session_id: str | None = None
        self._http = httpx.Client(
            timeout=httpx.Timeout(connect=5.0, read=120.0, write=10.0, pool=5.0),
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )
        self._verify_connection()

    def _verify_connection(self) -> None:
        """Verifica que opencode serve esté corriendo."""
        try:
            r = self._http.get(f"{self._base}/global/health")
            r.raise_for_status()
        except httpx.RequestError as exc:
            raise AIClientError(
                "No se pudo conectar a OpenCode.\n\n"
                "Abre OTRA terminal y ejecuta:\n\n"
                "  opencode serve\n\n"
                "Luego vuelve a abrir MagicAI."
            ) from exc

    def _ensure_session(self) -> str:
        """Crea una sesión de OpenCode si no existe."""
        if self._session_id:
            return self._session_id

        try:
            r = self._http.post(f"{self._base}/session", json={})
            r.raise_for_status()
            data = r.json()
            self._session_id = data["id"]
        except httpx.RequestError as exc:
            raise AIClientError(f"Error al crear sesión: {exc}") from exc
        except (KeyError, IndexError) as exc:
            raise AIClientError(
                f"Respuesta inesperada al crear sesión: {data}"
            ) from exc

        return self._session_id

    def _inject_system_prompt(self) -> None:
        """Inyecta el system prompt en la sesión."""
        session_id = self._ensure_session()
        try:
            self._http.post(
                f"{self._base}/session/{session_id}/message",
                json={
                    "parts": [{"type": "text", "text": SYSTEM_PROMPT}],
                    "noReply": True,
                },
            )
        except httpx.RequestError:
            pass

    def _inject_images(self, text: str) -> str:
        """Añade imágenes de Scryfall a cartas mencionadas que no tengan imagen."""
        # Buscar cartas ya con imagen (no duplicar)
        existing_urls = set(_IMG_URL_RE.findall(text))

        # Buscar nombres de cartas en negrita
        card_names = _BOLD_CARD_RE.findall(text)

        new_images: list[str] = []
        for name in card_names:
            # Generar URL de Scryfall
            encoded = urllib.parse.quote(name)
            url = f"https://api.scryfall.com/cards/named?format=image&fuzzy={encoded}"

            # Verificar si ya tiene imagen para esta carta
            if any(url in u for u in existing_urls):
                continue

            # Verificar que la URL devuelve imagen (HEAD request rápido)
            try:
                r = self._http.head(url, timeout=5.0, follow_redirects=True)
                if r.status_code == 200:
                    new_images.append(f"\n![{name}]({url})\n")
            except httpx.RequestError:
                continue

        if new_images:
            text = text.rstrip() + "\n" + "\n".join(new_images)

        return text

    # ── público ─────────────────────────────────────────────
    def chat(
        self,
        messages: list[dict[str, str]],
    ) -> str:
        """Envía la conversación y devuelve la respuesta de Big Pickle."""
        session_id = self._ensure_session()

        full_text = _build_prompt(messages)

        payload: dict[str, Any] = {
            "parts": [{"type": "text", "text": full_text}],
        }

        try:
            r = self._http.post(
                f"{self._base}/session/{session_id}/message",
                json=payload,
            )
            r.raise_for_status()
        except httpx.RequestError as exc:
            raise AIClientError(
                f"Error de conexión con OpenCode: {exc}"
            ) from exc

        body = r.text.strip()
        if not body:
            raise AIClientError(
                f"Respuesta vacía de OpenCode (HTTP {r.status_code})"
            )

        if r.status_code >= 400:
            raise AIClientError(
                f"Error HTTP {r.status_code}: {body[:500]}"
            )

        try:
            data: dict[str, Any] = r.json()
        except Exception as exc:
            raise AIClientError(
                f"No se pudo parsear la respuesta: {body[:300]}"
            ) from exc

        try:
            parts = data.get("parts", [])
            text_parts = [
                p["text"] for p in parts if p.get("type") == "text" and "text" in p
            ]
            reply = "\n".join(text_parts) if text_parts else data.get("info", {}).get("content", str(data))
        except Exception:
            reply = str(data)

        # Inyectar imágenes para cartas que no las tengan
        reply = self._inject_images(reply)

        return reply

    def close(self) -> None:
        """Cierra el cliente HTTP persistente."""
        self._http.close()


def _build_prompt(messages: list[dict[str, str]]) -> str:
    """Construye un prompt con el historial de conversación."""
    lines: list[str] = []
    lines.append(
        "Responde como Arcanum, experto en Magic: The Gathering. "
        "Sé claro, conciso y usa formato markdown.\n"
    )
    for msg in messages:
        role = "Usuario" if msg["role"] == "user" else "Arcanum"
        lines.append(f"[{role}]: {msg['content']}")
    lines.append("\n[Arcanum]:")
    return "\n".join(lines)
