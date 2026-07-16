"""Configuración global de la aplicación MagicAI."""

from pathlib import Path

from dotenv import load_dotenv

# Cargar variables de entorno desde .env (junto a main.py)
_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_ENV_FILE)

# ── Rutas base ──────────────────────────────────────────────
BASE_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = BASE_DIR / "data"
HISTORY_FILE: Path = DATA_DIR / "history.json"
FAVORITES_FILE: Path = DATA_DIR / "favorites.json"
IMAGE_CACHE_DIR: Path = DATA_DIR / "image_cache"

# ── OpenCode Server (local) ─────────────────────────────────
OPENCODE_HOST: str = "127.0.0.1"
OPENCODE_PORT: int = 4096

# ── App ─────────────────────────────────────────────────────
APP_NAME: str = "MagicAI - Asistente de Magic: The Gathering"
APP_VERSION: str = "2.0.0"
WINDOW_WIDTH: int = 1100
WINDOW_HEIGHT: int = 750

# ── Imágenes ────────────────────────────────────────────────
IMAGE_MAX_WIDTH: int = 300
IMAGE_MAX_HEIGHT: int = 420
IMAGE_DOWNLOAD_TIMEOUT: float = 15.0

# Asegurar que los directorios necesarios existen
DATA_DIR.mkdir(parents=True, exist_ok=True)
IMAGE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
