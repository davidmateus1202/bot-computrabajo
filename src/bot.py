"""Bot de control por Telegram (Nivel B).

Controlas todo el sistema con comandos desde Telegram:
    /buscar   -> busca y postula (te pide aprobacion por cada oferta)
    /prueba   -> modo seguro: busca y punta, pero NO postula
    /estado   -> resumen del historial (postuladas, descartadas, etc.)
    /ayuda    -> ayuda

Requisitos:
  - Haber iniciado sesion una vez:  python -m src.login
  - Tener el .env configurado (token, chat id, API key).

Ejecuta el bot (debe quedar corriendo):
    .venv\\Scripts\\python.exe -m src.bot

Diseno: el bucle principal es el UNICO que consume getUpdates de Telegram.
Las busquedas corren en un hilo aparte; las aprobaciones (botones) se enrutan
desde el bucle principal al hilo de la busqueda mediante un Event compartido.
"""
import sys
import threading

import requests

from . import config, db, main as worker, notifier
from .adapters.computrabajo import ComputrabajoAdapter

BASE = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}"

# Estado compartido entre el bucle principal y el hilo de busqueda
_pendientes: dict[str, dict] = {}   # clave_oferta -> {"event": Event, "ok": bool}
_lock_run = threading.Lock()
_corriendo = False

_AYUDA = (
    "🤖 <b>Auto-Postulador</b>\n\n"
    "/buscar — busca y postula (apruebas cada oferta)\n"
    "/prueba — modo seguro: busca y punta, NO postula\n"
    "/estado — resumen del historial\n"
    "/sesion — verifica si la sesion de Computrabajo sigue activa\n"
    "/ayuda — esta ayuda"
)


def _api(metodo: str, **params) -> dict:
    resp = requests.post(f"{BASE}/{metodo}", json=params, timeout=40)
    resp.raise_for_status()
    return resp.json()


# ---------- aprobacion enrutada por el bucle principal ----------
def _aprobar_via_bot(oferta, timeout_seg: int = 300) -> bool:
    """Envia botones y ESPERA (en el hilo de busqueda) a que el bucle
    principal reciba el clic y dispare el Event."""
    ev = threading.Event()
    _pendientes[oferta.clave] = {"event": ev, "ok": False}
    teclado = {"inline_keyboard": [[
        {"text": "✅ Postular", "callback_data": f"ok:{oferta.clave}"},
        {"text": "❌ Saltar", "callback_data": f"no:{oferta.clave}"},
    ]]}
    _api("sendMessage", chat_id=config.TELEGRAM_CHAT_ID, parse_mode="HTML",
         reply_markup=teclado,
         text=(f"¿Postularse?\n\n🔎 <b>{oferta.titulo}</b>\n"
               f"🏢 {oferta.empresa} — 📍 {oferta.ciudad}\n"
               f"⭐ Score: <b>{oferta.score}</b>\n💬 {oferta.razon_score}\n"
               f"🔗 {oferta.url}"))
    recibido = ev.wait(timeout_seg)
    estado = _pendientes.pop(oferta.clave, {"ok": False})
    if not recibido:
        notifier.enviar("⏱️ Sin respuesta, oferta omitida.")
        return False
    return estado["ok"]


# ---------- ejecucion de una busqueda (en hilo aparte) ----------
def _sesion_iniciada(adapter: ComputrabajoAdapter) -> bool:
    return adapter.esta_logueado()


def _verificar_sesion() -> None:
    """Comprueba si la sesion de Computrabajo sigue viva (sin postular)."""
    global _corriendo
    with _lock_run:
        if _corriendo:
            notifier.enviar("⚠️ Hay una busqueda en curso; intenta /sesion al terminar.")
            return
        _corriendo = True
    try:
        with ComputrabajoAdapter(headless=True) as adapter:
            if _sesion_iniciada(adapter):
                notifier.enviar("🟢 Sesion de Computrabajo ACTIVA. Listo para postular.")
            else:
                notifier.enviar("🔴 Sesion CAIDA. En el PC corre:\n"
                                "<code>python -m src.login</code>")
    except Exception as e:
        notifier.enviar(f"❌ Error verificando sesion: {e}")
    finally:
        _corriendo = False


def _ejecutar_run(dry_run: bool) -> None:
    global _corriendo
    with _lock_run:
        if _corriendo:
            notifier.enviar("⚠️ Ya hay una busqueda en curso. Espera a que termine.")
            return
        _corriendo = True
    try:
        perfil = config.cargar_perfil()
        notifier.enviar("🧪 Modo prueba: busco y punto, NO postulo." if dry_run
                        else "🤖 Buscando y postulando...")
        with ComputrabajoAdapter(headless=True) as adapter:
            if not dry_run and not _sesion_iniciada(adapter):
                notifier.enviar("🔒 No hay sesion de Computrabajo. En el PC corre:\n"
                                "<code>python -m src.login</code>\ny vuelve a intentar.")
                return
            n_post, resumen = worker.correr_busqueda(
                adapter, perfil, dry_run, aprobar=_aprobar_via_bot)
        etiqueta = "Coincidencias" if dry_run else "Postuladas"
        notifier.enviar(f"🏁 Listo.\n{etiqueta}: {n_post}\nHistorial: {resumen}")
    except Exception as e:
        notifier.enviar(f"❌ Error en la busqueda: {e}")
    finally:
        _corriendo = False


# ---------- manejo de updates (bucle principal) ----------
def _handle_callback(cb: dict) -> None:
    _api("answerCallbackQuery", callback_query_id=cb["id"])
    accion, _, clave = (cb.get("data", "")).partition(":")
    pend = _pendientes.get(clave)
    if pend:
        pend["ok"] = (accion == "ok")
        pend["event"].set()
    msg = cb.get("message", {})
    if msg:
        try:
            _api("editMessageReplyMarkup", chat_id=config.TELEGRAM_CHAT_ID,
                 message_id=msg["message_id"], reply_markup={"inline_keyboard": []})
        except Exception:
            pass


def _handle_message(msg: dict) -> None:
    if str(msg.get("chat", {}).get("id")) != str(config.TELEGRAM_CHAT_ID):
        return  # solo el dueño
    texto = (msg.get("text") or "").strip().lower()
    if texto.startswith("/buscar"):
        threading.Thread(target=_ejecutar_run, args=(False,), daemon=True).start()
    elif texto.startswith("/prueba") or texto.startswith("/dry"):
        threading.Thread(target=_ejecutar_run, args=(True,), daemon=True).start()
    elif texto.startswith("/estado"):
        notifier.enviar(f"📊 Historial: {db.resumen_estados()}")
    elif texto.startswith("/sesion"):
        threading.Thread(target=_verificar_sesion, daemon=True).start()
    elif texto.startswith("/ayuda") or texto.startswith("/start"):
        notifier.enviar(_AYUDA)
    else:
        notifier.enviar("No entiendo ese comando. Escribe /ayuda")


def main() -> None:
    errores = config.validar()
    if errores:
        print("Configuracion incompleta:")
        for e in errores:
            print("  -", e)
        sys.exit(1)

    db.init_db()
    # Registra el menu de comandos en Telegram
    try:
        _api("setMyCommands", commands=[
            {"command": "buscar", "description": "Buscar y postular"},
            {"command": "prueba", "description": "Modo seguro (no postula)"},
            {"command": "estado", "description": "Resumen del historial"},
            {"command": "sesion", "description": "Verificar sesion de Computrabajo"},
            {"command": "ayuda", "description": "Ayuda"},
        ])
    except Exception:
        pass

    notifier.enviar("✅ Bot activo. Escribe /ayuda para ver los comandos.")
    print("Bot escuchando... (Ctrl+C para detener)")

    offset = 0
    while True:
        try:
            resp = _api("getUpdates", offset=offset + 1, timeout=25,
                        allowed_updates=["message", "callback_query"])
        except Exception as e:
            print("Error en getUpdates:", e)
            continue
        for upd in resp.get("result", []):
            offset = upd["update_id"]
            try:
                if "callback_query" in upd:
                    _handle_callback(upd["callback_query"])
                elif "message" in upd:
                    _handle_message(upd["message"])
            except Exception as e:
                print("Error procesando update:", e)


if __name__ == "__main__":
    main()
