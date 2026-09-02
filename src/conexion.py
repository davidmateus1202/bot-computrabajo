"""Conexion a MySQL compartida por el worker (db.py) y la web (repositorio.py).

Opcion B del despliegue: la base de datos vive en el servidor y tanto el panel
(que corre 24/7 en produccion) como el bot (que corre en la PC del usuario, con
IP residencial) hablan con la MISMA base. Asi el panel ve en tiempo real lo que
el bot encuentra, y el bot lee las ofertas que el usuario aprueba en el panel.

Parametros de conexion: variables DB_* del .env (ver config.py).
El bot en la PC suele conectarse por un tunel SSH a 127.0.0.1:3306.
"""
from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor

from . import config

# Esquema unico de la tabla `ofertas` (incluye `respuestas`, que antes anadia la
# web con una migracion). Idempotente: seguro de ejecutar en cada arranque.
_ESQUEMA = """
CREATE TABLE IF NOT EXISTS ofertas (
    clave          VARCHAR(255) PRIMARY KEY,
    fuente         VARCHAR(64)  NOT NULL,
    id_externo     VARCHAR(190) NOT NULL,
    titulo         VARCHAR(512),
    empresa        VARCHAR(255),
    ciudad         VARCHAR(255),
    url            VARCHAR(1024),
    salario        VARCHAR(255),
    modalidad      VARCHAR(255),
    score          INT,
    razon_score    TEXT,
    estado         VARCHAR(32) DEFAULT 'nueva',
    preguntas      TEXT,
    respuestas     TEXT,
    visto_en       VARCHAR(40),
    actualizado_en VARCHAR(40)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""


def conectar() -> pymysql.connections.Connection:
    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
        connect_timeout=10,
    )


@contextmanager
def conexion():
    con = conectar()
    try:
        yield con
        con.commit()
    finally:
        con.close()


def crear_esquema() -> None:
    with conexion() as con, con.cursor() as cur:
        cur.execute(_ESQUEMA)


# --------- Helpers de consulta (placeholders estilo %s de PyMySQL) ---------
def fetch_all(sql: str, params: tuple = ()) -> list[dict]:
    with conexion() as con, con.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def fetch_one(sql: str, params: tuple = ()) -> dict | None:
    with conexion() as con, con.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def execute(sql: str, params: tuple = ()) -> int:
    """Ejecuta INSERT/UPDATE/DELETE y devuelve el numero de filas afectadas."""
    with conexion() as con, con.cursor() as cur:
        cur.execute(sql, params)
        return cur.rowcount
