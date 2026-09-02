"""Carga de configuracion: variables de entorno (.env) y perfil del candidato."""
import json
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")


def _bool(valor: str | None, por_defecto: bool = False) -> bool:
    if valor is None:
        return por_defecto
    return valor.strip().lower() in ("1", "true", "yes", "si", "on")


# --- Claude API ---
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")

# --- Telegram ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# --- Comportamiento ---
SCORE_MINIMO = int(os.getenv("SCORE_MINIMO", "70"))
MAX_POSTULACIONES_POR_RUN = int(os.getenv("MAX_POSTULACIONES_POR_RUN", "10"))
REQUIERE_APROBACION = _bool(os.getenv("REQUIERE_APROBACION"), True)

# --- Base de datos (MySQL, compartida entre el panel del servidor y el bot de la PC) ---
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "bot_computrabajo")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "bot_computrabajo")

# --- Login del panel web ---
PANEL_USER = os.getenv("PANEL_USER", "admin")
PANEL_PASSWORD = os.getenv("PANEL_PASSWORD", "")
# Clave para firmar la cookie de sesion. Si falta, se genera una efimera
# (las sesiones se invalidan en cada reinicio del servicio).
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)

# --- Rutas ---
DIR_DATA = RAIZ / "data"
DIR_DATA.mkdir(exist_ok=True)
# Carpeta donde Playwright guarda la sesion del navegador (login persistente)
DIR_SESION_NAVEGADOR = RAIZ / "playwright_user_data"


def cargar_perfil() -> dict:
    """Lee config/perfil.json con los datos derivados de la hoja de vida."""
    with open(RAIZ / "config" / "perfil.json", encoding="utf-8") as f:
        return json.load(f)


# Valores de ejemplo de .env.example: si siguen presentes, el .env no se edito.
_PLACEHOLDERS = {
    "sk-ant-xxxxxxxxxxxxxxxxxxxxxxxxx",
    "123456789:ABCdefGHIjklMNOpqrsTUVwxyz",
    "123456789",
}


def validar() -> list[str]:
    """Devuelve una lista de errores de configuracion (vacia si todo OK)."""
    errores = []
    if not ANTHROPIC_API_KEY:
        errores.append("Falta ANTHROPIC_API_KEY en .env")
    elif ANTHROPIC_API_KEY in _PLACEHOLDERS:
        errores.append("ANTHROPIC_API_KEY sigue con el valor de ejemplo: pon tu clave real.")
    if not TELEGRAM_BOT_TOKEN:
        errores.append("Falta TELEGRAM_BOT_TOKEN en .env")
    elif TELEGRAM_BOT_TOKEN in _PLACEHOLDERS:
        errores.append("TELEGRAM_BOT_TOKEN sigue con el valor de ejemplo: crea tu bot con @BotFather.")
    if not TELEGRAM_CHAT_ID:
        errores.append("Falta TELEGRAM_CHAT_ID en .env")
    elif TELEGRAM_CHAT_ID in _PLACEHOLDERS:
        errores.append("TELEGRAM_CHAT_ID sigue con el valor de ejemplo: obtenlo con @userinfobot.")
    return errores
