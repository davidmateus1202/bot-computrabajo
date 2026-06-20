"""Exporta/respalda la sesion de Computrabajo para moverla a un servidor.

Genera data/sesion_computrabajo.json (cookies + storage) como respaldo portable.
Para PRODUCCION, la forma mas fiable es copiar TODA la carpeta
playwright_user_data/ al servidor (el adapter usa contexto persistente).

Uso:
    .venv\\Scripts\\python.exe -m tools.exportar_sesion
"""
from pathlib import Path

from src import config
from src.adapters.computrabajo import ComputrabajoAdapter

DESTINO = config.DIR_DATA / "sesion_computrabajo.json"

with ComputrabajoAdapter(headless=True) as a:
    a._visitar_home()
    logueado = a.page.locator(
        "a[href*='logout'], a[href*='cerrar'], #userMenu").count() > 0
    if not logueado:
        print("⚠️  No hay sesion iniciada. Primero corre:  python -m src.login")
        raise SystemExit(1)

    a._context.storage_state(path=str(DESTINO))
    print(f"✅ Sesion exportada a: {DESTINO}")
    print(f"   (respaldo portable de cookies/storage)\n")
    print("Para mover la sesion COMPLETA al servidor, copia la carpeta:")
    print(f"   {Path(config.DIR_SESION_NAVEGADOR)}")
    print("   -> al mismo lugar en el servidor (es lo que usa el contexto persistente).")
