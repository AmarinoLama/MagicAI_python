"""Cliente HTTP para la API local de OpenCode (opencode serve)."""

from __future__ import annotations

from typing import Any

import httpx

from config.settings import OPENCODE_HOST, OPENCODE_PORT
from ai.prompts import SYSTEM_PROMPT


class AIClientError(Exception):
    """Error genérico del cliente de IA."""


class AIClient:
    """Cliente que se comunica con el servidor local de OpenCode."""

    def __init__(self) -> None:
        self._base = f"http://{OPENCODE_HOST}:{OPENCODE_PORT}"
        self._session_id: str | None = None
        self._verify_connection()

    def _verify_connection(self) -> None:
        """Verifica que opencode serve esté corriendo."""
        try:
            with httpx.Client(timeout=5.0) as client:
                r = client.get(f"{self._base}/global/health")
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
            with httpx.Client(timeout=10.0) as client:
                r = client.post(f"{self._base}/session", json={})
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
            with httpx.Client(timeout=10.0) as client:
                client.post(
                    f"{self._base}/session/{session_id}/message",
                    json={
                        "parts": [{"type": "text", "text": SYSTEM_PROMPT}],
                        "noReply": True,
                    },
                )
        except httpx.RequestError:
            pass  # no crítico

    # ── público ─────────────────────────────────────────────
    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """Envía la conversación y devuelve la respuesta de Big Pickle."""
        session_id = self._ensure_session()

        # Construir el texto completo con historial
        full_text = _build_prompt(messages)

        payload: dict[str, Any] = {
            "parts": [{"type": "text", "text": full_text}],
        }

        try:
            with httpx.Client(timeout=120.0) as client:
                r = client.post(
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

        # Extraer texto de las partes de la respuesta
        try:
            parts = data.get("parts", [])
            text_parts = [
                p["text"] for p in parts if p.get("type") == "text" and "text" in p
            ]
            if text_parts:
                return "\n".join(text_parts)
            # Si no hay partes de texto, devolver el mensaje completo
            return data.get("info", {}).get("content", str(data))
        except Exception:
            return str(data)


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
