"""Utilidades compartidas: fecha local, folios y errores de negocio."""
import zoneinfo
from datetime import date, datetime

from fastapi import HTTPException

TZ = zoneinfo.ZoneInfo("America/Tijuana")


def ahora() -> datetime:
    return datetime.now(TZ).replace(tzinfo=None, microsecond=0)


def hoy() -> date:
    return ahora().date()


def error(mensaje: str, codigo: int = 409):
    raise HTTPException(status_code=codigo, detail=mensaje)


def uno(cur, sql: str, params=(), que: str = "Registro", bloquear: bool = False) -> dict:
    cur.execute(sql + (" FOR UPDATE" if bloquear else ""), params)
    fila = cur.fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail=f"{que} no encontrado")
    return fila


def insertar(cur, tabla: str, datos: dict) -> int:
    # `tabla` y las columnas vienen siempre del código, nunca del usuario.
    columnas = ",".join(f"`{c}`" for c in datos)
    marcas = ",".join(["%s"] * len(datos))
    cur.execute(f"INSERT INTO {tabla} ({columnas}) VALUES ({marcas})", tuple(datos.values()))
    return cur.lastrowid


def actualizar(cur, tabla: str, datos: dict, id_: int):
    sets = ",".join(f"`{c}`=%s" for c in datos)
    cur.execute(f"UPDATE {tabla} SET {sets} WHERE id=%s", (*datos.values(), id_))


def folio(cur, serie: str) -> str:
    """Folio consecutivo por serie y año, p. ej. OP-2026-0001. Seguro ante dos usuarios a la vez."""
    clave = f"{serie}-{hoy().year}"
    cur.execute("INSERT INTO folios (serie, ultimo) VALUES (%s, LAST_INSERT_ID(1)) "
                "ON DUPLICATE KEY UPDATE ultimo = LAST_INSERT_ID(ultimo + 1)", (clave,))
    cur.execute("SELECT LAST_INSERT_ID() AS n")
    return f"{clave}-{cur.fetchone()['n']:04d}"
