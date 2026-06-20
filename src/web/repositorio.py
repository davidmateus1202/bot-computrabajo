"""Consultas SQL para la capa web, sobre la misma base que el worker (db.py).

Se mantiene aislado en src/web/ para no acoplar la API al worker: ambos
hablan unicamente a traves de la tabla `ofertas`. La web anade una columna
`respuestas` (migracion no destructiva) para guardar lo que el usuario contesta
a las preguntas de cada oferta.

Estados que maneja el flujo:
    nueva            -> recien encontrada por el scraper
    requiere_manual  -> tiene preguntas: el usuario debe responderlas en la web
    aprobada         -> lista para que el worker la postule (con/ sin respuestas)
    postulada        -> ya enviada
    descartada       -> el usuario la rechazo
    error            -> fallo al postular
"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .. import config

ESTADO_PENDIENTE = "requiere_manual"
ESTADO_APROBADA = "aprobada"
ESTADO_DESCARTADA = "descartada"


@contextmanager
def _conexion():
    con = sqlite3.connect(config.RUTA_DB)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def migrar() -> None:
    """Crea la tabla si no existe y anade la columna `respuestas` si falta.

    Idempotente: seguro de llamar en cada arranque de la API.
    """
    with _conexion() as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS ofertas (
                clave TEXT PRIMARY KEY, fuente TEXT NOT NULL, id_externo TEXT NOT NULL,
                titulo TEXT, empresa TEXT, ciudad TEXT, url TEXT, salario TEXT,
                modalidad TEXT, score INTEGER, razon_score TEXT,
                estado TEXT DEFAULT 'nueva', preguntas TEXT,
                visto_en TEXT, actualizado_en TEXT
            )
            """
        )
        columnas = {f["name"] for f in con.execute("PRAGMA table_info(ofertas)")}
        if "respuestas" not in columnas:
            con.execute("ALTER TABLE ofertas ADD COLUMN respuestas TEXT")


def _fila_a_dict(fila: sqlite3.Row) -> dict:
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
    with _conexion() as con:
        if estado:
            filas = con.execute(
                "SELECT * FROM ofertas WHERE estado = ? "
                "ORDER BY score DESC, actualizado_en DESC LIMIT ?",
                (estado, limite),
            ).fetchall()
        else:
            filas = con.execute(
                "SELECT * FROM ofertas "
                "ORDER BY actualizado_en DESC LIMIT ?",
                (limite,),
            ).fetchall()
        return [_fila_a_dict(f) for f in filas]


def obtener(clave: str) -> dict | None:
    with _conexion() as con:
        fila = con.execute("SELECT * FROM ofertas WHERE clave = ?", (clave,)).fetchone()
        return _fila_a_dict(fila) if fila else None


def resumen() -> dict[str, int]:
    with _conexion() as con:
        filas = con.execute(
            "SELECT estado, COUNT(*) c FROM ofertas GROUP BY estado"
        ).fetchall()
        return {f["estado"]: f["c"] for f in filas}


def _set_estado(clave: str, estado: str, respuestas: dict | None = None) -> bool:
    with _conexion() as con:
        if respuestas is not None:
            cur = con.execute(
                "UPDATE ofertas SET estado=?, respuestas=?, actualizado_en=? WHERE clave=?",
                (estado, json.dumps(respuestas, ensure_ascii=False), _ahora(), clave),
            )
        else:
            cur = con.execute(
                "UPDATE ofertas SET estado=?, actualizado_en=? WHERE clave=?",
                (estado, _ahora(), clave),
            )
        return cur.rowcount > 0


def responder(clave: str, respuestas: dict) -> bool:
    """Guarda las respuestas del usuario y deja la oferta lista para postular."""
    return _set_estado(clave, ESTADO_APROBADA, respuestas=respuestas)


def aprobar(clave: str) -> bool:
    """Aprueba una oferta sin preguntas para que el worker la postule."""
    return _set_estado(clave, ESTADO_APROBADA)


def descartar(clave: str) -> bool:
    return _set_estado(clave, ESTADO_DESCARTADA)
