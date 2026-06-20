"""Captura una pantalla de la web para revisar el diseno."""
from playwright.sync_api import sync_playwright

SALIDA = "tools/web_preview.png"

with sync_playwright() as pw:
    b = pw.chromium.launch()
    page = b.new_page(viewport={"width": 1280, "height": 1000}, device_scale_factor=2)
    page.goto("http://localhost:8000", wait_until="networkidle", timeout=30000)
    page.wait_for_timeout(1500)
    # Pestania "Todas" para mostrar tarjetas con datos
    try:
        page.locator('.tab[data-estado=""]').click()
        page.wait_for_timeout(1500)
    except Exception:
        pass
    page.wait_for_timeout(1000)  # deja cargar la fuente de iconos
    page.screenshot(path=SALIDA)
    print("Guardado:", SALIDA)
    b.close()
