"""Abre el detalle de la 1a oferta y prueba selectores de descripcion."""
import sys
from urllib.parse import quote_plus

from playwright.sync_api import sync_playwright

BASE = "https://co.computrabajo.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def main(headless: bool):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"])
        ctx = browser.new_context(
            locale="es-CO", user_agent=UA,
            viewport={"width": 1280, "height": 900},
            extra_http_headers={"Accept-Language": "es-CO,es;q=0.9,en;q=0.8"})
        ctx.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
        page = ctx.new_page()

        page.goto(BASE, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(2000)
        page.goto(f"{BASE}/trabajo-de-{quote_plus('desarrollador')}-en-bogota",
                  wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(2500)

        link = page.locator("article[data-id] h2 a.js-o-link").first
        href = link.get_attribute("href")
        url = href if href.startswith("http") else BASE + href
        print("Abriendo detalle:", url, "\n")
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(2500)

        print("== Conteo selectores de descripcion ==")
        for sel in ["div.box_detail", ".description", "p.mbB", "#job-description",
                    "div.fc_aux.mb20", "div[class*='detail']", "article p"]:
            try:
                print(f"  {sel:28} -> {page.locator(sel).count()}")
            except Exception as e:
                print(f"  {sel:28} -> error {e}")

        # Botones de postulacion en el detalle
        print("\n== Botones de postular en el detalle ==")
        for sel in ["button:has-text('Postular')", "a:has-text('Postular')",
                    "button:has-text('Aplicar')", ".js-btn-apply",
                    "[data-href-offer-apply]", "#ImprFloat .buttons_offer"]:
            try:
                print(f"  {sel:32} -> {page.locator(sel).count()}")
            except Exception as e:
                print(f"  {sel:32} -> error {e}")

        # Volcar bloque principal de texto
        for sel in ["div.box_detail", "div[class*='detail']", "article"]:
            loc = page.locator(sel).first
            if loc.count() > 0:
                print(f"\n== Texto de {sel} (primeros 800 chars) ==")
                print((loc.inner_text() or "")[:800])
                break

        if not headless:
            input("\nENTER para cerrar...")
        ctx.close()
        browser.close()


if __name__ == "__main__":
    main(headless="--headless" in sys.argv)
