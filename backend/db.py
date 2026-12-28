"""Acceso a la base de datos (MySQL / MariaDB / TiDB) y creación de tablas al arrancar."""
import logging
import os
from contextlib import contextmanager

import pymysql
from dbutils.pooled_db import PooledDB

logger = logging.getLogger(__name__)
pool = None


def init_db():
    global pool
    if pool is not None:
        return
    pool = PooledDB(
        creator=pymysql,
        maxconnections=15,
        mincached=1,
        maxcached=5,
        blocking=True,
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
        charset="utf8mb4",
        # DB_SSL=1 para bases que exigen TLS (TiDB Cloud, RDS, …).
        **({"ssl": {"ca": os.getenv("DB_SSL_CA", "/etc/ssl/certs/ca-certificates.crt")}}
           if os.getenv("DB_SSL", "0").strip().lower() in ("1", "true", "si", "yes") else {}),
    )
    from cajas import esquema
    esquema.crear_tablas(pool.connection)


def execute_read(sql: str, params=None):
    conn = pool.connection()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(sql, params or ())
            return list(cur.fetchall())
    finally:
        conn.close()


def execute_write(sql: str, params=None):
    conn = pool.connection()
    try:
        with conn.cursor() as cur:
            n = cur.execute(sql, params or ())
            conn.commit()
            return n
    finally:
        conn.close()


def execute_write_with_id(sql: str, params=None):
    conn = pool.connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            conn.commit()
            return cur.lastrowid
    finally:
        conn.close()


@contextmanager
def transaccion():
    """Varias operaciones que se guardan juntas o no se guarda ninguna. Entrega un cursor de diccionarios."""
    conn = pool.connection()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            # Tras esperar un bloqueo se leen los datos ya confirmados, no la foto anterior.
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            conn.begin()
            yield cur
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_db_connection():
    """Conexión directa del pool; quien la pide debe cerrarla."""
    return pool.connection() if pool is not None else None
