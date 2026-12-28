"""Órdenes de mantenimiento correctivo y preventivo."""
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from cajas.comun import actualizar, ahora, error, folio, hoy, insertar, uno
from cajas.roles import OFICINA, ROLES, requiere
from db import execute_read, transaccion

router = APIRouter(prefix="/api/cajas", tags=["mantenimiento"])
ATIENDE = ("admin", "lider", "planeacion")


class MantIn(BaseModel):
    maquina_id: int
    descripcion: str = Field(min_length=4, max_length=2000)
    tipo: str = "correctivo"
    prioridad: str = "media"
    plan_id: Optional[int] = None


@router.post("/mantenimientos")
def abrir(data: MantIn, user=Depends(requiere(*[r for r in ROLES if r != "visor"]))):
    """Cualquier persona puede reportar una falla."""
    if data.tipo not in ("correctivo", "preventivo") or data.prioridad not in ("baja", "media", "alta"):
        error("Tipo o prioridad inválidos", 422)
    with transaccion() as cur:
        uno(cur, "SELECT id FROM maquinas WHERE id=%s", (data.maquina_id,), "Máquina")
        if data.plan_id:
            uno(cur, "SELECT id FROM planes_preventivos WHERE id=%s AND maquina_id=%s", (data.plan_id, data.maquina_id), "Plan")
            cur.execute("SELECT COUNT(*) AS n FROM mantenimientos WHERE plan_id=%s AND estado='abierta'", (data.plan_id,))
            if cur.fetchone()["n"]:
                error("Ese preventivo ya tiene una orden abierta")
        f = folio(cur, "MTTO")
        insertar(cur, "mantenimientos", {"folio": f, **data.model_dump(), "usuario": user["username"]})
    return {"folio": f}


@router.get("/mantenimientos")
def listar(user=Depends(requiere(*OFICINA))):
    return execute_read(
        "SELECT t.id, t.folio, ma.nombre AS maquina, t.tipo, t.prioridad, t.descripcion, t.estado, t.responsable, "
        "t.solucion, t.usuario, t.creado_en, t.cerrada_en FROM mantenimientos t JOIN maquinas ma ON ma.id=t.maquina_id "
        "ORDER BY (t.estado='abierta') DESC, FIELD(t.prioridad,'alta','media','baja'), t.id DESC LIMIT 300")


class CierreIn(BaseModel):
    solucion: str = Field(min_length=4, max_length=2000)


@router.post("/mantenimientos/{id_}/cerrar")
def cerrar(id_: int, data: CierreIn, user=Depends(requiere(*ATIENDE))):
    with transaccion() as cur:
        t = uno(cur, "SELECT * FROM mantenimientos WHERE id=%s", (id_,), "Orden", bloquear=True)
        if t["estado"] != "abierta":
            error("Ya está cerrada")
        actualizar(cur, "mantenimientos", {"estado": "cerrada", "solucion": data.solucion,
                                           "responsable": user["username"], "cerrada_en": ahora()}, id_)
        if t["plan_id"]:
            plan = uno(cur, "SELECT * FROM planes_preventivos WHERE id=%s", (t["plan_id"],), "Plan", bloquear=True)
            actualizar(cur, "planes_preventivos", {"proxima": hoy() + timedelta(days=plan["cada_dias"])}, plan["id"])
    return {"ok": True}


@router.get("/preventivos-vencidos")
def vencidos(user=Depends(requiere(*OFICINA))):
    return execute_read(
        "SELECT p.id, p.maquina_id, ma.nombre AS maquina, p.actividad, p.proxima FROM planes_preventivos p "
        "JOIN maquinas ma ON ma.id=p.maquina_id WHERE p.activo=1 AND p.proxima<=%s ORDER BY p.proxima",
        (hoy() + timedelta(days=7),))
