"""API web (FastAPI) para revisar, responder y aprobar solicitudes de empleo.

Arranque:
    uvicorn src.web.api:app --reload --port 8000
    # luego abre http://localhost:8000

La web y el worker NO se comunican directo: ambos hablan via la tabla `ofertas`
(ver repositorio.py). El usuario responde preguntas o aprueba; el worker retoma
las ofertas en estado 'aprobada' en su siguiente ciclo.

Autenticacion: login propio con cookie de sesion firmada (no Basic Auth). Las
credenciales se configuran en el .env (PANEL_USER / PANEL_PASSWORD).
"""
import secrets
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware

from . import repositorio
from .. import config, control

DIR_WEB = Path(__file__).resolve().parent
DIR_STATIC = DIR_WEB / "static"

app = FastAPI(title="Asistente de Postulaciones", version="0.2.0")

# Cookie de sesion firmada (HttpOnly + Secure). 7 dias de duracion.
app.add_middleware(
    SessionMiddleware,
    secret_key=config.SECRET_KEY,
    session_cookie="bot_session",
    https_only=True,
    same_site="lax",
    max_age=7 * 24 * 3600,
)


@app.on_event("startup")
def _startup() -> None:
    repositorio.migrar()


# ----------------------------- Auth ---------------------------------
def require_auth(request: Request) -> None:
    """Dependencia: 401 si no hay sesion iniciada."""
    if not request.session.get("user"):
        raise HTTPException(401, "No autenticado")


def _credenciales_validas(usuario: str, password: str) -> bool:
    if not config.PANEL_PASSWORD:   # sin password configurada => nadie entra
        return False
    ok_user = secrets.compare_digest(usuario, config.PANEL_USER)
    ok_pass = secrets.compare_digest(password, config.PANEL_PASSWORD)
    return ok_user and ok_pass


class LoginIn(BaseModel):
    usuario: str
    password: str


@app.post("/api/login")
def post_login(payload: LoginIn, request: Request) -> dict:
    if not _credenciales_validas(payload.usuario, payload.password):
        raise HTTPException(401, "Usuario o contraseña incorrectos")
    request.session["user"] = payload.usuario
    return {"ok": True}


@app.post("/api/logout")
def post_logout(request: Request) -> dict:
    request.session.clear()
    return {"ok": True}


# ----------------------------- Esquemas -----------------------------
class RespuestasIn(BaseModel):
    respuestas: dict[str, str]


# ------------------------------ API ---------------------------------
@app.get("/api/resumen", dependencies=[Depends(require_auth)])
def get_resumen() -> dict:
    return repositorio.resumen()


@app.get("/api/ofertas", dependencies=[Depends(require_auth)])
def get_ofertas(estado: str | None = None) -> list[dict]:
    """Lista ofertas. Por defecto (?estado=requiere_manual) trae las pendientes."""
    return repositorio.listar(estado=estado)


@app.get("/api/ofertas/{clave:path}", dependencies=[Depends(require_auth)])
def get_oferta(clave: str) -> dict:
    oferta = repositorio.obtener(clave)
    if not oferta:
        raise HTTPException(404, "Oferta no encontrada")
    return oferta


@app.post("/api/ofertas/{clave:path}/responder", dependencies=[Depends(require_auth)])
def post_responder(clave: str, payload: RespuestasIn) -> dict:
    if not repositorio.obtener(clave):
        raise HTTPException(404, "Oferta no encontrada")
    repositorio.responder(clave, payload.respuestas)
    return {"ok": True, "estado": repositorio.ESTADO_APROBADA}


@app.post("/api/ofertas/{clave:path}/aprobar", dependencies=[Depends(require_auth)])
def post_aprobar(clave: str) -> dict:
    if not repositorio.aprobar(clave):
        raise HTTPException(404, "Oferta no encontrada")
    return {"ok": True, "estado": repositorio.ESTADO_APROBADA}


@app.post("/api/ofertas/{clave:path}/descartar", dependencies=[Depends(require_auth)])
def post_descartar(clave: str) -> dict:
    if not repositorio.descartar(clave):
        raise HTTPException(404, "Oferta no encontrada")
    return {"ok": True, "estado": repositorio.ESTADO_DESCARTADA}


# --------------------- Control del bot (ON/OFF) ---------------------
@app.get("/api/sistema/estado", dependencies=[Depends(require_auth)])
def sistema_estado() -> dict:
    return control.estado()


@app.post("/api/sistema/encender", dependencies=[Depends(require_auth)])
def sistema_encender() -> dict:
    return control.iniciar()


@app.post("/api/sistema/apagar", dependencies=[Depends(require_auth)])
def sistema_apagar() -> dict:
    return control.detener()


# --------------------------- Frontend -------------------------------
@app.get("/login")
def login_page() -> FileResponse:
    return FileResponse(DIR_STATIC / "login.html")


@app.get("/")
def index(request: Request):
    # Sin sesion -> manda al login. Con sesion -> sirve el panel (SPA).
    if not request.session.get("user"):
        return RedirectResponse("/login", status_code=302)
    return FileResponse(DIR_STATIC / "index.html")


# Monta el resto de estaticos (app.js, styles.css, login) en /static
app.mount("/static", StaticFiles(directory=DIR_STATIC), name="static")
