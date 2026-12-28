"""Órdenes de compra, recepción por lotes, existencias y ajustes."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from cajas.comun import actualizar, ahora, error, folio, insertar, uno
from cajas.roles import OFICINA, requiere
from db import execute_read, transaccion

router = APIRouter(prefix="/api/cajas", tags=["almacen"])
COMPRA = ("admin", "almacen")
TOL = 0.0005


class CompraIn(BaseModel):
    proveedor_id: int
    material_id: int
    cantidad: float = Field(gt=0, lt=1e9)
    costo_unitario: float = Field(0, ge=0, lt=1e7)
    fecha_requerida: Optional[date] = None


@router.post("/compras")
def crear_compra(data: CompraIn, user=Depends(requiere(*COMPRA))):
    with transaccion() as cur:
        uno(cur, "SELECT id FROM proveedores WHERE id=%s", (data.proveedor_id,), "Proveedor")
        uno(cur, "SELECT id FROM materiales WHERE id=%s", (data.material_id,), "Material")
        f = folio(cur, "OC")
        id_ = insertar(cur, "ordenes_compra", {"folio": f, **data.model_dump()})
    return {"id": id_, "folio": f}


@router.get("/compras")
def compras(user=Depends(requiere(*OFICINA))):
    return execute_read(
        "SELECT o.id, o.folio, pr.nombre AS proveedor, CONCAT(m.codigo,' · ',m.descripcion) AS material, m.unidad, "
        "o.cantidad, o.recibido, o.costo_unitario, o.fecha_requerida, o.estado FROM ordenes_compra o "
        "JOIN proveedores pr ON pr.id=o.proveedor_id JOIN materiales m ON m.id=o.material_id ORDER BY o.id DESC LIMIT 500")


class RecepcionIn(BaseModel):
    cantidad: float = Field(gt=0, lt=1e9)
    lote_proveedor: str = Field("", max_length=60)


def _nuevo_lote(cur, material_id, proveedor_id, orden_id, lote_prov, cantidad, usuario, nota):
    f = folio(cur, "LOT")
    id_ = insertar(cur, "lotes_material", {
        "folio": f, "material_id": material_id, "proveedor_id": proveedor_id, "orden_compra_id": orden_id,
        "lote_proveedor": lote_prov, "cantidad_inicial": cantidad, "disponible": cantidad, "fecha": ahora()})
    insertar(cur, "movimientos", {"material_id": material_id, "lote_id": id_, "tipo": "entrada", "cantidad": cantidad,
                                  "usuario": usuario, "nota": nota, "fecha": ahora()})
    return id_, f


@router.post("/compras/{id_}/recibir")
def recibir(id_: int, data: RecepcionIn, user=Depends(requiere(*COMPRA))):
    """El material entra en cuarentena hasta que Calidad lo libere."""
    with transaccion() as cur:
        oc = uno(cur, "SELECT * FROM ordenes_compra WHERE id=%s", (id_,), "Orden de compra", bloquear=True)
        if oc["estado"] not in ("abierta", "parcial"):
            error("La orden de compra ya está cerrada")
        lote_id, lote = _nuevo_lote(cur, oc["material_id"], oc["proveedor_id"], id_, data.lote_proveedor.strip(),
                                    data.cantidad, user["username"], f"Recepción {oc['folio']}")
        total = float(oc["recibido"]) + data.cantidad
        actualizar(cur, "ordenes_compra", {"recibido": total,
                                           "estado": "recibida" if total >= float(oc["cantidad"]) - TOL else "parcial"}, id_)
    return {"lote_id": lote_id, "folio": lote}


@router.put("/compras/{id_}/cerrar")
def cerrar_compra(id_: int, user=Depends(requiere(*COMPRA))):
    with transaccion() as cur:
        uno(cur, "SELECT id FROM ordenes_compra WHERE id=%s", (id_,), "Orden de compra", bloquear=True)
        actualizar(cur, "ordenes_compra", {"estado": "cerrada"}, id_)
    return {"ok": True}


@router.get("/lotes")
def lotes(user=Depends(requiere(*OFICINA))):
    return execute_read(
        "SELECT l.id, l.folio, CONCAT(m.codigo,' · ',m.descripcion) AS material, l.lote_proveedor, pr.nombre AS proveedor, "
        "l.cantidad_inicial, l.disponible, m.unidad, l.estado, l.fecha FROM lotes_material l "
        "JOIN materiales m ON m.id=l.material_id LEFT JOIN proveedores pr ON pr.id=l.proveedor_id "
        "ORDER BY (l.disponible>0) DESC, l.id DESC LIMIT 500")


@router.get("/existencias")
def existencias(user=Depends(requiere(*OFICINA))):
    filas = execute_read(
        "SELECT m.id, m.codigo, m.descripcion, m.unidad, m.stock_minimo, "
        "COALESCE(SUM(CASE WHEN l.estado='liberado' THEN l.disponible END),0) AS disponible, "
        "COALESCE(SUM(CASE WHEN l.estado='cuarentena' THEN l.disponible END),0) AS cuarentena, "
        "(SELECT COALESCE(SUM(GREATEST(om.requerido-om.surtido,0)),0) FROM op_materiales om "
        "  JOIN ordenes_produccion op ON op.id=om.op_id WHERE om.material_id=m.id "
        "  AND op.estado IN ('planeada','surtida','en_proceso')) AS comprometido, "
        "(SELECT COALESCE(SUM(oc.cantidad-oc.recibido),0) FROM ordenes_compra oc WHERE oc.material_id=m.id "
        "  AND oc.estado IN ('abierta','parcial')) AS por_recibir "
        "FROM materiales m LEFT JOIN lotes_material l ON l.material_id=m.id WHERE m.activo=1 "
        "GROUP BY m.id, m.codigo, m.descripcion, m.unidad, m.stock_minimo ORDER BY m.codigo")
    for f in filas:
        libre = float(f["disponible"]) - float(f["comprometido"])
        f["libre"] = round(libre, 3)
        f["pedir"] = libre + float(f["por_recibir"]) + float(f["cuarentena"]) < float(f["stock_minimo"] or 0) - TOL
    return filas


class AjusteIn(BaseModel):
    cantidad_real: float = Field(ge=0, lt=1e9)
    motivo: str = Field(min_length=4, max_length=255)


@router.post("/lotes/{id_}/ajustar")
def ajustar(id_: int, data: AjusteIn, user=Depends(requiere(*COMPRA))):
    with transaccion() as cur:
        lote = uno(cur, "SELECT * FROM lotes_material WHERE id=%s", (id_,), "Lote", bloquear=True)
        diferencia = round(data.cantidad_real - float(lote["disponible"]), 3)
        actualizar(cur, "lotes_material", {"disponible": data.cantidad_real}, id_)
        insertar(cur, "movimientos", {"material_id": lote["material_id"], "lote_id": id_, "tipo": "ajuste",
                                      "cantidad": diferencia, "usuario": user["username"], "nota": data.motivo, "fecha": ahora()})
    return {"diferencia": diferencia}


class InventarioInicialIn(BaseModel):
    material_id: int
    cantidad: float = Field(gt=0, lt=1e9)
    lote_proveedor: str = Field("", max_length=60)


@router.post("/lotes")
def inventario_inicial(data: InventarioInicialIn, user=Depends(requiere("admin"))):
    """Carga de existencias al arrancar el sistema (sin orden de compra). Quedan liberadas."""
    with transaccion() as cur:
        uno(cur, "SELECT id FROM materiales WHERE id=%s", (data.material_id,), "Material")
        id_, f = _nuevo_lote(cur, data.material_id, None, None, data.lote_proveedor, data.cantidad,
                             user["username"], "Inventario inicial")
        actualizar(cur, "lotes_material", {"estado": "liberado"}, id_)
    return {"id": id_, "folio": f}
