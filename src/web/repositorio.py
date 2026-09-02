"""Consultas SQL para la capa web, sobre la misma base que el worker (db.py).

Se mantiene aislado en src/web/ para no acoplar la API al worker: ambos
hablan unicamente a traves de la tabla `ofertas`. La columna `respuestas`
guarda lo que el usuario contesta a las preguntas de cada oferta.

Estados que maneja el flujo:
    nueva            -> recien encontrada por el scraper
    requiere_manual  -> tiene preguntas: el usuario debe responderlas en la web
    aprobada         -> lista para que el worker la postule (con/ sin respuestas)
    postulada        -> ya enviada
    descartada       -> el usuario la rechazo
    error            -> fallo al postular
"""
import json
from datetime import datetime, timezone

from .. import conexion

ESTADO_PENDIENTE = "requiere_manual"
ESTADO_APROBADA = "aprobada"
ESTADO_DESCARTADA = "descartada"


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def migrar() -> None:
    """Crea la tabla si no existe. Idempotente: seguro en cada arranque de la API."""
    conexion.crear_esquema()


def _fila_a_dict(fila: dict) -> dict:
    d = dict(fila)
    # `preguntas` se guarda como texto con saltos de linea; `respuestas` como JSON.
    preguntas = [p for p in (d.get("preguntas") or "").split("\n") if p.strip()]
    try:
        respuestas = json.loads(d.get("respuestas") or "{}")
    except json.JSONDecodeError:
        respuestas = {}
    d["preguntas"] = preguntas
    d["respuestas"] = respuestas
    return d


def listar(estado: str | None = None, limite: int = 200) -> list[dict]:
    if estado:
        filas = conexion.fetch_all(
            "SELECT * FROM ofertas WHERE estado = %s "
            "ORDER BY score DESC, actualizado_en DESC LIMIT %s",
            (estado, limite),
        )
    else:
        filas = conexion.fetch_all(
            "SELECT * FROM ofertas ORDER BY actualizado_en DESC LIMIT %s",
            (limite,),
        )
    return [_fila_a_dict(f) for f in filas]


def obtener(clave: str) -> dict | None:
    fila = conexion.fetch_one("SELECT * FROM ofertas WHERE clave = %s", (clave,))
    return _fila_a_dict(fila) if fila else None


def resumen() -> dict[str, int]:
    filas = conexion.fetch_all(
        "SELECT estado, COUNT(*) c FROM ofertas GROUP BY estado"
    )
    return {f["estado"]: f["c"] for f in filas}


def _set_estado(clave: str, estado: str, respuestas: dict | None = None) -> bool:
    if respuestas is not None:
        return conexion.execute(
            "UPDATE ofertas SET estado=%s, respuestas=%s, actualizado_en=%s WHERE clave=%s",
            (estado, json.dumps(respuestas, ensure_ascii=False), _ahora(), clave),
        ) > 0
    return conexion.execute(
        "UPDATE ofertas SET estado=%s, actualizado_en=%s WHERE clave=%s",
        (estado, _ahora(), clave),
    ) > 0


def responder(clave: str, respuestas: dict) -> bool:
    """Guarda las respuestas del usuario y deja la oferta lista para postular."""
    return _set_estado(clave, ESTADO_APROBADA, respuestas=respuestas)


def aprobar(clave: str) -> bool:
    """Aprueba una oferta sin preguntas para que el worker la postule."""
    return _set_estado(clave, ESTADO_APROBADA)


def descartar(clave: str) -> bool:
    return _set_estado(clave, ESTADO_DESCARTADA)
