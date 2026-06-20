"""Obtiene tu TELEGRAM_CHAT_ID automaticamente.

Pasos:
  1. Pon tu TELEGRAM_BOT_TOKEN en el archivo .env
  2. En Telegram, escribele cualquier mensaje a tu bot (ej. "hola")
  3. Ejecuta:  .venv\\Scripts\\python.exe -m tools.obtener_chat_id
"""
import requests

from src import config

TOKEN = config.TELEGRAM_BOT_TOKEN

if not TOKEN or TOKEN in getattr(config, "_PLACEHOLDERS", set()):
    print("Primero pon tu TELEGRAM_BOT_TOKEN real en el archivo .env")
    raise SystemExit(1)

resp = requests.get(f"https://api.telegram.org/bot{TOKEN}/getUpdates", timeout=30)
datos = resp.json()

if not datos.get("ok"):
    print("Telegram respondio con error:", datos)
    raise SystemExit(1)

updates = datos.get("result", [])
if not updates:
    print("No hay mensajes todavia.")
    print(">>> Escribele 'hola' a tu bot en Telegram y vuelve a ejecutar esto.")
    raise SystemExit(0)

ids = {}
for upd in updates:
    msg = upd.get("message") or upd.get("edited_message") or {}
    chat = msg.get("chat", {})
    if chat.get("id"):
        nombre = chat.get("first_name") or chat.get("title") or chat.get("username", "")
        ids[chat["id"]] = nombre

print("Chat IDs encontrados:")
for cid, nombre in ids.items():
    print(f"   TELEGRAM_CHAT_ID={cid}   ({nombre})")
print("\nCopia el numero en tu archivo .env (linea TELEGRAM_CHAT_ID=).")
