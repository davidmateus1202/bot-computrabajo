"""Inspecciona el HTML real de Computrabajo para descubrir los selectores.

Ejecuta:  .venv\\Scripts\\python.exe tools\\inspeccionar.py
"""
import re
import sys
from urllib.parse import quote_plus

from playwright.sync_api import sync_playwright

BASE = "https://co.computrabajo.com"
PALABRA = "desarrollador"
CIUDAD = "bogota"


UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def main(headless: bool):
    url = f"{BASE}/trabajo-de-{quote_plus(PALABRA)}-en-{CIUDAD}"
    print(f"Navegando a: {url}\n")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = browser.new_context(
            locale="es-CO",
            viewport={"width": 1280, "height": 900},
            user_agent=UA,
            extra_http_headers={
                "Accept-Language": "es-CO,es;q=0.9,en;q=0.8",
                "Accept": ("text/html,application/xhtml+xml,application/xml;"
                           "q=0.9,image/avif,image/webp,*/*;q=0.8"),
                "Upgrade-Insecure-Requests": "1",
            },
        )
        # Oculta navigator.webdriver (señal tipica de bot)
        context.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"
        )
        page = context.new_page()

        # 1) Visitar primero la home para recibir cookies
        print("Paso 1: home para obtener cookies...")
        page.goto(BASE, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(2500)
        print("  home ->", page.title())

        # 2) Ahora la busqueda
        print("Paso 2: pagina de busqueda...")
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(3000)

        print("TITULO PAGINA:", page.title())
        print("URL FINAL:", page.url, "\n")

        # Probar varios selectores candidatos para las tarjetas de oferta
        candidatos = [
            "article.box_offer", "article[data-id]", "article",
            "[data-id-offer]", ".js-o-link", ".iO", "div.box_offer",
        ]
        print("== Conteo por selector candidato ==")
        for sel in candidatos:
            try:
                print(f"  {sel:30} -> {page.locator(sel).count()}")
            except Exception as e:
                print(f"  {sel:30} -> error {e}")

        # Volcar el HTML de la primera tarjeta que parezca una oferta
        for sel in ["article[data-id]", "article.box_offer", "article"]:
            loc = page.locator(sel).first
            if loc.count() > 0:
                html = loc.evaluate("el => el.outerHTML")
                print(f"\n== HTML de la 1a tarjeta ({sel}) ==")
                print(html[:2500])
                break
        else:
            # Guardar el HTML completo para inspeccionar offline
            with open("tools/pagina.html", "w", encoding="utf-8") as f:
                f.write(page.content())
            print("\nNo se hallaron tarjetas. HTML completo -> tools/pagina.html")

        if not headless:
            input("\nENTER para cerrar el navegador...")
        context.close()
        browser.close()


if __name__ == "__main__":
    main(headless="--headless" in sys.argv)
