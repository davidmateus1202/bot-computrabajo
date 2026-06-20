"""Inspector SEGURO del flujo de postulacion (NO postula a nada).

Que hace:
  1. Abre Chromium con tu sesion guardada (si no hay, te pide iniciar sesion).
  2. Busca 'desarrollador de software en bogota' y toma la 1a oferta.
  3. Abre su detalle y reporta TODOS los elementos de postulacion que
     encuentra (boton/span/atributos), SIN hacer clic en postular.

Asi vemos el selector real del boton "Postularme" estando logueado, para
corregir el metodo postular() del adapter.

Ejecuta (en TU terminal, porque el login es interactivo):
    .venv\\Scripts\\python.exe -m tools.inspeccionar_apply
"""
from src.adapters.computrabajo import ComputrabajoAdapter

with ComputrabajoAdapter(headless=False) as a:
    # 1) Asegura sesion (la 1a vez te pide loguearte a mano)
    a.asegurar_login()

    # 2) Primera oferta de una busqueda tipica
    a._visitar_home()
    a.page.goto("https://co.computrabajo.com/trabajo-de-desarrollador-de-software-en-bogota",
                wait_until="domcontentloaded", timeout=45000)
    a.page.wait_for_timeout(2500)
    link = a.page.locator("article[data-id] h2 a.js-o-link").first
    href = link.get_attribute("href")
    url = href if href.startswith("http") else "https://co.computrabajo.com" + href
    url = url.split("#")[0]
    print("\nOferta de prueba:", (link.inner_text() or '').strip())
    print("URL:", url)

    # 3) Abrir detalle e inspeccionar SIN postular
    a.page.goto(url, wait_until="domcontentloaded", timeout=45000)
    a.page.wait_for_timeout(2000)

    print("\n== ¿Hay sesion iniciada? ==")
    logout = a.page.locator("a[href*='logout'], a[href*='cerrar-sesion']").count()
    print("  indicios de sesion (logout link):", logout)

    print("\n== Candidatos a boton/enlace de postular en el DETALLE ==")
    candidatos = [
        "button:has-text('Postular')", "a:has-text('Postular')",
        "button:has-text('Aplicar')", "a:has-text('Aplicar')",
        "button:has-text('Inscribirme')", ".js-btn-apply",
        "[data-href-offer-apply]", "[shortcut-apply-ac]",
        "#ImprFloat button", ".buttons_offer button", "form button[type='submit']",
    ]
    for sel in candidatos:
        try:
            n = a.page.locator(sel).count()
            if n:
                el = a.page.locator(sel).first
                txt = (el.inner_text() or "").strip()[:40]
                print(f"  {sel:34} -> {n}  texto='{txt}'")
            else:
                print(f"  {sel:34} -> 0")
        except Exception as e:
            print(f"  {sel:34} -> error {e}")

    # Volcar el HTML de la zona de acciones (cabecera de la oferta)
    for sel in ["#ImprFloat", ".buttons_offer", "div[class*='apply']", "header"]:
        loc = a.page.locator(sel).first
        if loc.count() > 0:
            print(f"\n== HTML de {sel} (primeros 1500 chars) ==")
            print(loc.evaluate("el => el.outerHTML")[:1500])
            break

    input("\n>>> Inspeccion lista. Copia esta salida y pegamela. ENTER para cerrar...")
