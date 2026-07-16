"""Punto de entrada de la aplicación MagicAI."""

from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication

from config.settings import APP_NAME, BASE_DIR, OPENCODE_HOST, OPENCODE_PORT
from ui.main_window import MainWindow


def load_stylesheet(app: QApplication) -> None:
    qss_path = BASE_DIR / "ui" / "styles.qss"
    if qss_path.exists():
        app.setStyleSheet(qss_path.read_text(encoding="utf-8"))


def main() -> None:
    print(f"[MagicAI] Conectando a OpenCode en {OPENCODE_HOST}:{OPENCODE_PORT}")
    print(f"[MagicAI] Asegurate de tener 'opencode serve' corriendo en otra terminal")

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Segoe UI", 13))

    load_stylesheet(app)

    window = MainWindow()
    window.show()

    exit_code = app.exec()
    window.close()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
