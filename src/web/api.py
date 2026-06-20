"""API web (FastAPI) para revisar, responder y aprobar solicitudes de empleo.

Arranque:
    uvicorn src.web.api:app --reload --port 8000
    # luego abre http://localhost:8000

La web y el worker NO se comunican directo: ambos hablan via la tabla `ofertas`
(ver repositorio.py). El usuario responde preguntas o aprueba; el worker retoma
las ofertas en estado 'aprobada' en su siguiente ciclo.
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import repositorio
from .. import control

DIR_WEB = Path(__file__).resolve().parent
DIR_STATIC = DIR_WEB / "static"

app = FastAPI(title="Asistente de Postulaciones", version="0.1.0")


@app.on_event("startup")
def _startup() -> None:
    repositorio.migrar()


# ----------------------------- Esquemas -----------------------------
class RespuestasIn(BaseModel):
    respuestas: dict[str, str]


# ------------------------------ API ---------------------------------
@app.get("/api/resumen")
def get_resumen() -> dict:
    return repositorio.resumen()


@app.get("/api/ofertas")
def get_ofertas(estado: str | None = None) -> list[dict]:
    """Lista ofertas. Por defecto (?estado=requiere_manual) trae las pendientes."""
    return repositorio.listar(estado=estado)


@app.get("/api/ofertas/{clave:path}")
def get_oferta(clave: str) -> dict:
    oferta = repositorio.obtener(clave)
    if not oferta:
        raise HTTPException(404, "Oferta no encontrada")
    return oferta


@app.post("/api/ofertas/{clave:path}/responder")
def post_responder(clave: str, payload: RespuestasIn) -> dict:
    if not repositorio.obtener(clave):
        raise HTTPException(404, "Oferta no encontrada")
    repositorio.responder(clave, payload.respuestas)
    return {"ok": True, "estado": repositorio.ESTADO_APROBADA}


@app.post("/api/ofertas/{clave:path}/aprobar")
def post_aprobar(clave: str) -> dict:
    if not repositorio.aprobar(clave):
        raise HTTPException(404, "Oferta no encontrada")
    return {"ok": True, "estado": repositorio.ESTADO_APROBADA}


@app.post("/api/ofertas/{clave:path}/descartar")
def post_descartar(clave: str) -> dict:
    if not repositorio.descartar(clave):
        raise HTTPException(404, "Oferta no encontrada")
    return {"ok": True, "estado": repositorio.ESTADO_DESCARTADA}


# --------------------- Control del bot (ON/OFF) ---------------------
@app.get("/api/sistema/estado")
def sistema_estado() -> dict:
    return control.estado()


@app.post("/api/sistema/encender")
def sistema_encender() -> dict:
    return control.iniciar()


@app.post("/api/sistema/apagar")
def sistema_apagar() -> dict:
    return control.detener()


# --------------------------- Frontend -------------------------------
@app.get("/")
def index() -> FileResponse:
    return FileResponse(DIR_STATIC / "index.html")


# Monta el resto de estaticos (app.js, styles.css) en /static
app.mount("/static", StaticFiles(directory=DIR_STATIC), name="static")
