"""Prueba el adapter REAL (buscar + parseo), sin Telegram ni Claude."""
from src.adapters.computrabajo import ComputrabajoAdapter

with ComputrabajoAdapter(headless=True) as adapter:
    print("Buscando 'desarrollador' en 'bogota'...\n")
    ofertas = list(adapter.buscar("desarrollador", "bogota", max_resultados=5))
    print(f"Encontradas: {len(ofertas)}\n")
    for i, o in enumerate(ofertas, 1):
        print(f"[{i}] {o.titulo}")
        print(f"    empresa : {o.empresa}")
        print(f"    ciudad  : {o.ciudad}")
        print(f"    id      : {o.id_externo}")
        print(f"    url     : {o.url[:90]}")
        print(f"    apply   : {(o.apply_url or '(vacio)')[:90]}")
        print()

    if ofertas:
        print("== Probando cargar_descripcion de la 1a oferta ==")
        desc = adapter.cargar_descripcion(ofertas[0])
        print(f"Longitud descripcion: {len(desc)} chars")
        print(desc[:400] if desc else "(sin descripcion)")
