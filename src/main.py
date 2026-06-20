"""Orquestador del MVP: busca -> puntua -> aprueba en Telegram -> postula.

Uso:
    python -m src.main            # ejecucion normal (navegador visible)
    python -m src.main --headless # sin ventana (solo cuando ya hay sesion guardada)
"""
import random
import sys
import time

from . import config, db, matcher, notifier
from .adapters.computrabajo import ComputrabajoAdapter
from .models import Oferta


def _pausa_humana(segundos: float = 7.0) -> None:
    """Espera con jitter aleatorio para imitar a un humano (anti-baneo/403).

    Pausas mas largas reducen el riesgo de que Computrabajo limite tu IP.
    """
    time.sleep(segundos + random.uniform(0, segundos * 0.6))


def _es_relevante(oferta: Oferta, perfil: dict) -> bool:
    """Pre-filtro gratis (sin IA): descarta vacantes que NO son de software.

    En espaniol "desarrollador" es ambiguo (gastronomico, de negocio,
    inmobiliario, comercial...). Aqui filtramos por palabras de exclusion y
    exigimos al menos una senal tecnica antes de gastar tokens de Claude.
    """
    texto = f"{oferta.titulo} {oferta.descripcion}".lower()
    prefs = perfil.get("preferencias", {})

    # 1) Si contiene una palabra prohibida -> fuera
    if any(p.lower() in texto for p in prefs.get("evitar_palabras", [])):
        return False

    # 2) Debe tener al menos una senal de desarrollo de software
    senales = [s.lower() for s in perfil.get("skills", [])]
    senales += [s.lower() for s in prefs.get("senales_tecnicas", [])]
    return any(s in texto for s in senales)


def procesar_oferta(adapter: ComputrabajoAdapter, oferta: Oferta, perfil: dict,
                    postuladas: list[str], dry_run: bool = False,
                    aprobar=None) -> None:
    # 'aprobar' es la funcion que pide aprobacion (CLI o Telegram).
    if aprobar is None:
        aprobar = notifier.pedir_aprobacion
    if db.ya_vista(oferta.clave):
        return

    # Enriquecer descripcion
    adapter.cargar_descripcion(oferta)

    # Pre-filtro gratis: descarta lo que no es software ANTES de llamar a la IA
    if not _es_relevante(oferta, perfil):
        print(f"  [---] (descartada por filtro) {oferta.titulo}")
        db.guardar_oferta(oferta, estado="descartada")
        return

    # Puntuar con IA (segundo control de calidad)
    oferta.score, oferta.razon_score = matcher.puntuar(oferta, perfil)
    db.guardar_oferta(oferta, estado="nueva")
    print(f"  [{oferta.score:>3}] {oferta.titulo} — {oferta.empresa}")

    if oferta.score < config.SCORE_MINIMO:
        db.marcar_estado(oferta.clave, "descartada")
        return

    notifier.notificar_oferta(oferta)

    # MODO SEGURO: mostramos el match pero NO postulamos (ni tocamos el apply).
    if dry_run:
        postuladas.append(oferta.clave)  # se usa solo para el conteo del preview
        db.marcar_estado(oferta.clave, "preview")
        print(f"        [DRY-RUN] Coincide (score {oferta.score}) — NO se postula.")
        return

    # ¿Aprobacion manual?
    if config.REQUIERE_APROBACION:
        if not aprobar(oferta):
            db.marcar_estado(oferta.clave, "descartada")
            return

    # Postular
    resultado = adapter.postular(oferta)
    db.marcar_estado(oferta.clave, resultado.estado, resultado.preguntas)

    if resultado.estado == "requiere_manual":
        notifier.enviar(
            f"✋ <b>Requiere respuesta manual</b>\n"
            f"{oferta.titulo} — {oferta.empresa}\n"
            f"Preguntas:\n- " + "\n- ".join(resultado.preguntas) + f"\n🔗 {oferta.url}"
        )
    elif resultado.exito:
        postuladas.append(oferta.clave)
        notifier.enviar(f"✅ Postulado: {oferta.titulo} — {oferta.empresa}")
    else:
        notifier.enviar(f"⚠️ Error al postular: {oferta.titulo}\n{resultado.detalle}")

    _pausa_humana()


def correr_busqueda(adapter: ComputrabajoAdapter, perfil: dict, dry_run: bool,
                    aprobar=None) -> tuple[int, dict]:
    """Bucle de busqueda reutilizable (lo usan el CLI y el bot de Telegram).

    Devuelve (n_postuladas, resumen_estados). NO hace login ni abre/cierra el
    navegador: el adapter ya debe estar listo y con sesion si se va a postular.
    """
    db.init_db()
    postuladas: list[str] = []
    for ciudad in perfil["ciudades"]:
        for palabra in perfil["palabras_clave_busqueda"]:
            if len(postuladas) >= config.MAX_POSTULACIONES_POR_RUN:
                break
            print(f"\n== {palabra} en {ciudad} ==")
            try:
                ofertas = list(adapter.buscar(palabra, ciudad, max_resultados=10))
            except Exception as e:
                print(f"  Error buscando: {e}")
                continue

            for oferta in ofertas:
                if len(postuladas) >= config.MAX_POSTULACIONES_POR_RUN:
                    break
                try:
                    procesar_oferta(adapter, oferta, perfil, postuladas, dry_run, aprobar)
                except Exception as e:
                    print(f"  Error procesando {oferta.url}: {e}")
                _pausa_humana(5.0)   # pausa mayor entre ofertas (anti-403)
    return len(postuladas), db.resumen_estados()


def main() -> None:
    errores = config.validar()
    if errores:
        print("Configuracion incompleta:")
        for e in errores:
            print("  -", e)
        print("\nCopia .env.example a .env y completa los valores.")
        sys.exit(1)

    headless = "--headless" in sys.argv
    dry_run = "--dry-run" in sys.argv
    perfil = config.cargar_perfil()
    db.init_db()

    if dry_run:
        print(">>> MODO SEGURO (--dry-run): se buscara y puntuara, "
              "pero NO se postulara a nada.\n")
        notifier.enviar("🧪 <b>Modo prueba (dry-run)</b>: busco y punto ofertas, "
                        "pero NO postulo a nada.")
    else:
        notifier.enviar("🤖 Iniciando busqueda de empleos...")

    with ComputrabajoAdapter(headless=headless) as adapter:
        # En dry-run no hace falta login (no se postula); evita el paso manual.
        if not dry_run:
            adapter.asegurar_login()
        n_post, resumen = correr_busqueda(adapter, perfil, dry_run)

    etiqueta = "Coincidencias (preview)" if dry_run else "Postuladas esta vez"
    notifier.enviar(
        ("🏁 Prueba terminada.\n" if dry_run else "🏁 Busqueda terminada.\n")
        + f"{etiqueta}: {n_post}\n"
        f"Historial: {resumen}"
    )
    print("\nResumen:", resumen)


if __name__ == "__main__":
    main()
