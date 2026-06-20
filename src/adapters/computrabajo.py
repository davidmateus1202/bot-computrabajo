"""Adapter de Computrabajo (Colombia) basado en Playwright.

Selectores VERIFICADOS en vivo (junio 2026) contra el HTML real del portal.
Si en el futuro dejan de funcionar, usa tools/inspeccionar.py para re-mapearlos.

== Anti-bloqueo (IMPORTANTE) ==
Computrabajo devuelve 403 a un headless Chromium "pelado". Para evitarlo:
  1. User-Agent realista (sin "HeadlessChrome").
  2. Visitar primero la home para recibir cookies antes de buscar.
  3. Ocultar navigator.webdriver.
Esto esta confirmado: sin estos 3 pasos -> 403; con ellos -> 200 y 20 ofertas.

== Login / postulacion ==
La postulacion va a candidato.co.computrabajo.com (subdominio con sesion).
Usamos contexto PERSISTENTE: inicias sesion UNA vez a mano y queda guardada.
"""
from collections.abc import Iterator
from urllib.parse import quote_plus

from playwright.sync_api import Page, sync_playwright

from .. import config
from ..models import Oferta, ResultadoPostulacion
from .base import AdapterPortal

BASE = "https://co.computrabajo.com"

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def _slug(texto: str) -> str:
    return quote_plus(texto.strip().lower().replace(" ", "-"))


class ComputrabajoAdapter(AdapterPortal):
    nombre = "computrabajo"

    def __init__(self, headless: bool = False):
        self.headless = headless
        self._pw = None
        self._context = None
        self.page: Page | None = None
        self._home_visitada = False

    # ---- ciclo de vida ----
    def __enter__(self):
        self._pw = sync_playwright().start()
        self._context = self._pw.chromium.launch_persistent_context(
            user_data_dir=str(config.DIR_SESION_NAVEGADOR),
            headless=self.headless,
            viewport={"width": 1280, "height": 900},
            locale="es-CO",
            user_agent=_UA,
            args=["--disable-blink-features=AutomationControlled"],
            extra_http_headers={
                "Accept-Language": "es-CO,es;q=0.9,en;q=0.8",
            },
        )
        # Oculta la senial de automatizacion en cada pagina nueva
        self._context.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"
        )
        self.page = self._context.pages[0] if self._context.pages else self._context.new_page()
        return self

    def __exit__(self, *_):
        if self._context:
            self._context.close()
        if self._pw:
            self._pw.stop()

    def _visitar_home(self) -> None:
        """Obtiene cookies de la home (necesario para no recibir 403)."""
        if self._home_visitada:
            return
        self.page.goto(BASE, wait_until="domcontentloaded", timeout=45000)
        self.page.wait_for_timeout(2000)
        self._home_visitada = True

    # Pagina que SOLO carga con sesion; si no, redirige a /acceso (login).
    URL_PROTEGIDA = "https://candidato.co.computrabajo.com/candidate/cv/edit/"

    def esta_logueado(self) -> bool:
        """Deteccion fiable: navega a una pagina del candidato y comprueba que
        NO redirija al login. (La home muestra 'Crea tu cuenta' aun logueado,
        por eso no sirve mirar la home.)"""
        try:
            self.page.goto(self.URL_PROTEGIDA, wait_until="domcontentloaded",
                           timeout=45000)
            self.page.wait_for_timeout(1500)
            url = self.page.url.lower()
            return not any(x in url for x in
                           ["/acceso", "/login", "signin", "accounts.google"])
        except Exception:
            return False

    def asegurar_login(self) -> None:
        """Espera a que el usuario inicie sesion a mano (solo la 1a vez)."""
        self._visitar_home()
        if self.esta_logueado():
            return
        # esta_logueado() ya dejo la ventana en la pagina de acceso/login
        input(
            "\n>>> Inicia sesion en Computrabajo en la ventana del navegador.\n"
            ">>> Al terminar, vuelve aqui y presiona ENTER para continuar...\n"
        )

    # ---- busqueda (selectores verificados) ----
    def buscar(self, palabra_clave: str, ciudad: str, max_resultados: int) -> Iterator[Oferta]:
        self._visitar_home()
        url = f"{BASE}/trabajo-de-{_slug(palabra_clave)}-en-{_slug(ciudad)}"
        self.page.goto(url, wait_until="domcontentloaded", timeout=45000)
        self.page.wait_for_timeout(2500)

        tarjetas = self.page.locator("article[data-id]")
        total = min(tarjetas.count(), max_resultados)
        for i in range(total):
            t = tarjetas.nth(i)
            try:
                id_externo = (t.get_attribute("data-id") or "").strip()
                link = t.locator("h2 a.js-o-link").first
                titulo = (link.inner_text() or "").strip()
                href = link.get_attribute("href") or ""
                url_oferta = href if href.startswith("http") else BASE + href

                # Empresa: link con atributo propio (tarjetas con rating) o el
                # parrafo simple (tarjetas sin rating).
                empresa = (_texto(t, "a[offer-grid-article-company-url]")
                           or _texto(t, "p.dFlex.vm_fx"))
                # Ciudad: el 2o parrafo fs16 (el que NO es el de empresa con dFlex).
                ciudad_txt = _texto(t, "p.fs16.fc_base.mt5:not(.dFlex) span.mr10") or ciudad
                # Salario y modalidad: por icono (pueden no existir).
                salario = _texto(t, "span.dIB:has(span.i_salary)")
                modalidad = _texto(t, "span.dIB:has(span.i_home_office)")

                # URL directa de postulacion (atributo verificado)
                apply_el = t.locator("[data-href-offer-apply]").first
                apply_url = (apply_el.get_attribute("data-href-offer-apply")
                             if apply_el.count() > 0 else "")
            except Exception:
                continue

            if not titulo:
                continue
            yield Oferta(
                fuente=self.nombre,
                id_externo=id_externo or url_oferta.rstrip("/").split("/")[-1],
                titulo=titulo,
                empresa=empresa,
                ciudad=ciudad_txt,
                url=url_oferta.split("#")[0],
                apply_url=apply_url or "",
            )

    def cargar_descripcion(self, oferta: Oferta) -> str:
        """Abre el detalle y arma la descripcion con los parrafos del cuerpo."""
        try:
            self.page.goto(oferta.url, wait_until="domcontentloaded", timeout=45000)
            self.page.wait_for_timeout(1200)
            partes = []
            parrafos = self.page.locator("p.mbB")
            for i in range(min(parrafos.count(), 12)):
                txt = (parrafos.nth(i).inner_text() or "").strip()
                if txt:
                    partes.append(txt)
            # Requisitos suelen ir en listas
            items = self.page.locator("div.box_detail ul li")
            for i in range(min(items.count(), 20)):
                txt = (items.nth(i).inner_text() or "").strip()
                if txt:
                    partes.append("- " + txt)
            oferta.descripcion = "\n".join(partes)
            return oferta.descripcion
        except Exception:
            return ""

    # ---- postulacion ----
    # El boton real es <a class="b_primary big ..." data-href-offer-apply ...>Aplicar</a>
    # Hay que CLICKEARLO (dispara el JS). Navegar a data-href-offer-apply da 404.
    # Cuando ya aplicaste, aparece <a class="b_primary big postulated">Postulado</a>.
    _SEL_APLICAR = "a.b_primary.big[data-href-offer-apply]"
    _SEL_POSTULADO = "a.b_primary.big.postulated, a[already-applied-btn]"

    def _ya_aplicado(self) -> bool:
        """True si el boton 'Postulado' esta visible (postulacion confirmada)."""
        try:
            pos = self.page.locator(self._SEL_POSTULADO).first
            return pos.count() > 0 and pos.is_visible()
        except Exception:
            return False

    def _boton_aplicar_visible(self):
        """Devuelve el primer boton 'Aplicar' visible, o None."""
        botones = self.page.locator(self._SEL_APLICAR)
        for i in range(botones.count()):
            b = botones.nth(i)
            try:
                if b.is_visible():
                    return b
            except Exception:
                continue
        return None

    def postular(self, oferta: Oferta) -> ResultadoPostulacion:
        """Clic en el boton 'Aplicar' real del detalle. Si hay preguntas ->
        requiere_manual. Verifica que la postulacion quede confirmada."""
        try:
            self.page.goto(oferta.url, wait_until="domcontentloaded", timeout=45000)
            self.page.wait_for_timeout(1500)

            if "/acceso" in self.page.url.lower() or "/login" in self.page.url.lower():
                return ResultadoPostulacion(
                    False, "error", "Redirige a login: sesion caida. Corre src.login.")

            if self._ya_aplicado():
                return ResultadoPostulacion(True, "postulado", "Ya estabas postulado.")

            boton = self._boton_aplicar_visible()
            if boton is None:
                return ResultadoPostulacion(
                    False, "error",
                    "No encontre el boton 'Aplicar' (¿sesion caida o ya aplicado?).")

            boton.click()
            self.page.wait_for_timeout(2800)  # espera el JS de postulacion / modal

            # ¿La oferta abrio preguntas del reclutador?
            preguntas = self._detectar_preguntas()
            if preguntas:
                return ResultadoPostulacion(
                    False, "requiere_manual",
                    "La oferta pide responder preguntas. Resuelvela a mano.",
                    preguntas=preguntas)

            # Verificar que realmente quedo postulado
            self.page.wait_for_timeout(1200)
            if self._ya_aplicado():
                return ResultadoPostulacion(True, "postulado", "Postulacion enviada ✓")

            return ResultadoPostulacion(
                False, "error",
                "Hice clic en 'Aplicar' pero no pude confirmar la postulacion. "
                "Revisa la oferta manualmente.")
        except Exception as e:
            return ResultadoPostulacion(False, "error", f"Excepcion: {e}")

    def _detectar_preguntas(self) -> list[str]:
        """Detecta preguntas (killer questions) VISIBLES tras clic en Aplicar."""
        preguntas: list[str] = []
        candidatos = self.page.locator(
            "form label, .killer-question, .question, [class*='question'] label, "
            "fieldset legend"
        )
        for i in range(min(candidatos.count(), 25)):
            el = candidatos.nth(i)
            try:
                if not el.is_visible():   # ignora plantillas ocultas
                    continue
                txt = (el.inner_text() or "").strip()
            except Exception:
                continue
            if txt and txt not in preguntas and ("?" in txt or len(txt) > 25):
                preguntas.append(txt)
        return preguntas


def _texto(scope, selector: str) -> str:
    """Texto del primer selector (lista separada por comas) que matchee."""
    for sel in selector.split(","):
        try:
            loc = scope.locator(sel.strip()).first
            if loc.count() > 0:
                t = (loc.inner_text() or "").strip()
                if t:
                    return t
        except Exception:
            continue
    return ""
