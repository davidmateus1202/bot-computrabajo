"""Persistencia en SQLite: historial de ofertas vistas y postulaciones."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config
from .models import Oferta

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS ofertas (
    clave        TEXT PRIMARY KEY,
    fuente       TEXT NOT NULL,
    id_externo   TEXT NOT NULL,
    titulo       TEXT,
    empresa      TEXT,
    ciudad       TEXT,
    url          TEXT,
    salario      TEXT,
    modalidad    TEXT,
    score        INTEGER,
    razon_score  TEXT,
    estado       TEXT DEFAULT 'nueva',   -- nueva | postulada | requiere_manual | descartada | error
    preguntas    TEXT,
    visto_en     TEXT,
    actualizado_en TEXT
);
"""


@contextmanager
def _conexion():
    con = sqlite3.connect(config.RUTA_DB)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db() -> None:
    with _conexion() as con:
        con.executescript(_ESQUEMA)


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ya_vista(clave: str) -> bool:
    with _conexion() as con:
        fila = con.execute("SELECT 1 FROM ofertas WHERE clave = ?", (clave,)).fetchone()
        return fila is not None


def guardar_oferta(oferta: Oferta, estado: str = "nueva") -> None:
    """Inserta o actualiza una oferta."""
    with _conexion() as con:
        con.execute(
            """
            INSERT INTO ofertas (clave, fuente, id_externo, titulo, empresa, ciudad,
                                 url, salario, modalidad, score, razon_score, estado,
                                 visto_en, actualizado_en)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(clave) DO UPDATE SET
                score=excluded.score,
                razon_score=excluded.razon_score,
                estado=excluded.estado,
                actualizado_en=excluded.actualizado_en
            """,
            (
                oferta.clave, oferta.fuente, oferta.id_externo, oferta.titulo,
                oferta.empresa, oferta.ciudad, oferta.url, oferta.salario,
                oferta.modalidad, oferta.score, oferta.razon_score, estado,
                _ahora(), _ahora(),
            ),
        )


def marcar_estado(clave: str, estado: str, preguntas: list[str] | None = None) -> None:
    with _conexion() as con:
        con.execute(
            "UPDATE ofertas SET estado=?, preguntas=?, actualizado_en=? WHERE clave=?",
            (estado, "\n".join(preguntas or []), _ahora(), clave),
        )


def resumen_estados() -> dict[str, int]:
    with _conexion() as con:
        filas = con.execute(
            "SELECT estado, COUNT(*) c FROM ofertas GROUP BY estado"
        ).fetchall()
        return {f["estado"]: f["c"] for f in filas}
