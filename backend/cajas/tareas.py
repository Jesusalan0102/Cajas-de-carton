"""Tareas asignables a técnicos, con evidencia fotográfica y revisión."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from auth import verify_token
from cajas.comun import actualizar, error, insertar, uno
from cajas.roles import requiere
from db import execute_read, transaccion

router = APIRouter(prefix="/api/cajas", tags=["tareas"])
JEFES = ("admin", "lider", "calidad", "planeacion")


class TareaIn(BaseModel):
    titulo: str = Field(..., min_length=3, max_length=120)
    descripcion: str = Field("", max_length=1000)
    asignado: str = Field(..., max_length=80)
    vence: Optional[date] = None


class RevisionIn(BaseModel):
    aprobar: bool
    comentario: str = Field("", max_length=255)


@router.get("/tareas")
def listar(user=Depends(verify_token)):
    sql = ("SELECT t.*, (SELECT COUNT(*) FROM adjuntos a WHERE a.entidad='tarea' AND a.entidad_id=t.id) AS evidencias "
           "FROM tareas t ")
    propias = user["role"] == "tecnico"
    return execute_read(sql + ("WHERE t.asignado=%s " if propias else "") + "ORDER BY t.id DESC LIMIT 200",
                        (user["username"],) if propias else ())


@router.get("/tareas/tecnicos")
def tecnicos(user=Depends(requiere(*JEFES))):
    return execute_read("SELECT username FROM users WHERE role IN ('tecnico','lider') ORDER BY username")


@router.post("/tareas")
def crear(data: TareaIn, user=Depends(requiere(*JEFES))):
    with transaccion() as cur:
        uno(cur, "SELECT id FROM users WHERE username=%s AND role IN ('tecnico','lider')", (data.asignado,), "Técnico")
        insertar(cur, "tareas", {**data.model_dump(), "creado_por": user["username"]})
    return {"ok": True}


@router.post("/tareas/{id_}/enviar")
def enviar(id_: int, user=Depends(verify_token)):
    with transaccion() as cur:
        t = uno(cur, "SELECT * FROM tareas WHERE id=%s", (id_,), "Tarea", bloquear=True)
        if t["asignado"] != user["username"]:
            error("Solo la persona asignada puede enviarla", 403)
        if t["estado"] not in ("pendiente", "rechazada"):
            error("La tarea ya fue enviada")
        cur.execute("SELECT COUNT(*) AS n FROM adjuntos WHERE entidad='tarea' AND entidad_id=%s", (id_,))
        if not cur.fetchone()["n"]:
            error("Sube al menos una foto de evidencia")
        actualizar(cur, "tareas", {"estado": "en_revision"}, id_)
    return {"ok": True}


@router.post("/tareas/{id_}/revisar")
def revisar(id_: int, data: RevisionIn, user=Depends(requiere(*JEFES))):
    if not data.aprobar and not data.comentario.strip():
        error("Explica por qué se rechaza", 422)
    with transaccion() as cur:
        t = uno(cur, "SELECT estado FROM tareas WHERE id=%s", (id_,), "Tarea", bloquear=True)
        if t["estado"] != "en_revision":
            error("La tarea no está en revisión")
        actualizar(cur, "tareas", {"estado": "aprobada" if data.aprobar else "rechazada",
                                   "comentario": data.comentario, "revisado_por": user["username"]}, id_)
    return {"ok": True}
