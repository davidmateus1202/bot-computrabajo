"""Persistencia en MySQL: historial de ofertas vistas y postulaciones.

La conexion (y el esquema de la tabla `ofertas`) vive en src/conexion.py, que
comparten el worker y la capa web para hablar con la MISMA base de datos.
"""
from datetime import datetime, timezone

from . import conexion
from .models import Oferta


def init_db() -> None:
    conexion.crear_esquema()


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ya_vista(clave: str) -> bool:
    return conexion.fetch_one("SELECT 1 FROM ofertas WHERE clave = %s", (clave,)) is not None


def guardar_oferta(oferta: Oferta, estado: str = "nueva") -> None:
    """Inserta o actualiza una oferta (upsert por clave)."""
    conexion.execute(
        """
        INSERT INTO ofertas (clave, fuente, id_externo, titulo, empresa, ciudad,
                             url, salario, modalidad, score, razon_score, estado,
                             visto_en, actualizado_en)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) AS nuevo
        ON DUPLICATE KEY UPDATE
            score=nuevo.score,
            razon_score=nuevo.razon_score,
            estado=nuevo.estado,
            actualizado_en=nuevo.actualizado_en
        """,
        (
            oferta.clave, oferta.fuente, oferta.id_externo, oferta.titulo,
            oferta.empresa, oferta.ciudad, oferta.url, oferta.salario,
            oferta.modalidad, oferta.score, oferta.razon_score, estado,
            _ahora(), _ahora(),
        ),
    )


def marcar_estado(clave: str, estado: str, preguntas: list[str] | None = None) -> None:
    conexion.execute(
        "UPDATE ofertas SET estado=%s, preguntas=%s, actualizado_en=%s WHERE clave=%s",
        (estado, "\n".join(preguntas or []), _ahora(), clave),
    )


def resumen_estados() -> dict[str, int]:
    filas = conexion.fetch_all(
        "SELECT estado, COUNT(*) c FROM ofertas GROUP BY estado"
    )
    return {f["estado"]: f["c"] for f in filas}
