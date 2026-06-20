"""Cliente ligero de Telegram para notificar y pedir aprobacion manual.

Usa directamente la Bot API via HTTP (requests), sin dependencias pesadas.
"""
import time

import requests

from . import config
from .models import Oferta

_BASE = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}"


def _api(metodo: str, **params) -> dict:
    resp = requests.post(f"{_BASE}/{metodo}", json=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def enviar(texto: str) -> None:
    """Envia un mensaje simple."""
    _api("sendMessage", chat_id=config.TELEGRAM_CHAT_ID, text=texto,
         parse_mode="HTML", disable_web_page_preview=False)


def notificar_oferta(oferta: Oferta) -> None:
    """Notifica una oferta encontrada (sin pedir accion)."""
    enviar(
        f"🔎 <b>{oferta.titulo}</b>\n"
        f"🏢 {oferta.empresa} — 📍 {oferta.ciudad}\n"
        f"⭐ Score: <b>{oferta.score}</b>\n"
        f"💬 {oferta.razon_score}\n"
        f"🔗 {oferta.url}"
    )


def pedir_aprobacion(oferta: Oferta, timeout_seg: int = 300) -> bool:
    """Envia la oferta con botones Aprobar/Rechazar y espera la respuesta.

    Devuelve True si el usuario aprueba, False si rechaza o expira el tiempo.
    """
    teclado = {
        "inline_keyboard": [[
            {"text": "✅ Postular", "callback_data": f"ok:{oferta.clave}"},
            {"text": "❌ Saltar", "callback_data": f"no:{oferta.clave}"},
        ]]
    }
    msg = _api(
        "sendMessage",
        chat_id=config.TELEGRAM_CHAT_ID,
        text=(
            f"¿Postularse a esta oferta?\n\n"
            f"🔎 <b>{oferta.titulo}</b>\n"
            f"🏢 {oferta.empresa} — 📍 {oferta.ciudad}\n"
            f"⭐ Score: <b>{oferta.score}</b>\n"
            f"💬 {oferta.razon_score}\n"
            f"🔗 {oferta.url}"
        ),
        parse_mode="HTML",
        reply_markup=teclado,
    )
    message_id = msg["result"]["message_id"]
    return _esperar_callback(oferta.clave, message_id, timeout_seg)


def _esperar_callback(clave: str, message_id: int, timeout_seg: int) -> bool:
    """Hace long-polling de getUpdates esperando el clic del usuario."""
    limite = time.time() + timeout_seg
    ultimo_update = 0
    while time.time() < limite:
        resp = _api("getUpdates", offset=ultimo_update + 1, timeout=20,
                    allowed_updates=["callback_query"])
        for upd in resp.get("result", []):
            ultimo_update = upd["update_id"]
            cb = upd.get("callback_query")
            if not cb:
                continue
            data = cb.get("data", "")
            # Confirma el clic para quitar el "reloj" en el boton
            _api("answerCallbackQuery", callback_query_id=cb["id"])
            if data.endswith(clave):
                aprobado = data.startswith("ok:")
                _api("editMessageReplyMarkup", chat_id=config.TELEGRAM_CHAT_ID,
                     message_id=message_id, reply_markup={"inline_keyboard": []})
                return aprobado
    enviar("⏱️ Tiempo de espera agotado, oferta omitida.")
    return False
