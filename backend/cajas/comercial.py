"""Cotizaciones y pedidos de venta."""
import json
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from cajas import calculo
from cajas.comun import actualizar, error, folio, hoy, insertar, uno
from cajas.roles import requiere
from db import execute_read, transaccion

router = APIRouter(prefix="/api/cajas", tags=["comercial"])
VENDE = ("admin", "ventas")
VE_PRECIOS = ("admin", "ventas", "visor")


class CotizarIn(BaseModel):
    producto_id: int
    cantidad: int = Field(gt=0, le=10_000_000)
    merma_pct: float = Field(6, ge=0, le=50)
    conversion_pza: float = Field(0.90, ge=0)
    costo_tinta_m2: float = Field(0.35, ge=0)
    costo_union: float = Field(0.25, ge=0)
    preparacion: float = Field(600, ge=0)
    herramental: float = Field(0, ge=0)
    indirectos_pct: float = Field(18, ge=0, le=200)
    margen_pct: float = Field(25, ge=0, lt=100)


def _calcular(cur, data: CotizarIn) -> tuple:
    p = uno(cur, "SELECT * FROM productos WHERE id=%s AND activo=1", (data.producto_id,), "Producto")
    if not p["material_id"]:
        error("La ficha técnica no tiene material principal")
    m = uno(cur, "SELECT * FROM materiales WHERE id=%s", (p["material_id"],), "Material")
    area = calculo.area_m2(float(p["lamina_largo_mm"]), float(p["lamina_ancho_mm"]))
    cajas_hoja = max(p["piezas_por_hoja"] or 1, 1)
    area_caja = area / cajas_hoja
    costo = float(m["costo_unitario"] or 0)
    costo_m2 = {"m2": costo, "kg": costo * float(m["gramaje"] or 0) / 1000,
                "hoja": costo / (area if area else 1)}.get(m["unidad"])
    if costo_m2 is None:
        error("El material principal debe estar en m², kg u hoja para poder cotizar")
    if costo_m2 <= 0:
        error("El material no tiene costo (o le falta el gramaje)")
    r = calculo.costear(data.cantidad, area_caja, costo_m2, p["tintas"] or 0, merma_pct=data.merma_pct,
                        costo_tinta_m2=data.costo_tinta_m2, costo_union=data.costo_union if p["union_tipo"] != "ninguno" else 0,
                        conversion_pza=data.conversion_pza, preparacion=data.preparacion,
                        herramental=data.herramental, indirectos_pct=data.indirectos_pct, margen_pct=data.margen_pct)
    bct = 0.0
    if p["estilo"] == "0201":
        bct = calculo.bct_mckee_kgf(float(m["ect"] or 0), float(p["largo_mm"]), float(p["ancho_mm"]), p["flauta"])
    r.update(area_m2_por_caja=round(area_caja, 4), peso_kg_por_caja=round(calculo.peso_kg(area_caja, float(m["gramaje"] or 0)), 4),
             bct_estimado_kgf=bct)
    return p, r


@router.post("/cotizaciones/calcular")
def calcular(data: CotizarIn, user=Depends(requiere(*VENDE))):
    with transaccion() as cur:
        return _calcular(cur, data)[1]


@router.post("/cotizaciones")
def crear_cotizacion(data: CotizarIn, user=Depends(requiere(*VENDE))):
    with transaccion() as cur:
        p, r = _calcular(cur, data)
        f = folio(cur, "COT")
        id_ = insertar(cur, "cotizaciones", {
            "folio": f, "cliente_id": p["cliente_id"], "producto_id": p["id"], "cantidad": data.cantidad,
            "costo_total": r["costo_total"], "precio_unitario": r["precio_unitario"], "precio_total": r["precio_total"],
            "desglose": json.dumps({**r, "parametros": data.model_dump()}), "vigencia": hoy() + timedelta(days=15),
            "usuario": user["username"]})
    return {"id": id_, "folio": f, **r}


@router.get("/cotizaciones")
def cotizaciones(user=Depends(requiere(*VE_PRECIOS))):
    return execute_read(
        "SELECT q.id, q.folio, cl.nombre AS cliente, CONCAT(p.codigo,' · ',p.nombre) AS producto, q.cantidad, "
        "q.costo_total, q.precio_unitario, q.precio_total, q.vigencia, q.estado FROM cotizaciones q "
        "JOIN clientes cl ON cl.id=q.cliente_id JOIN productos p ON p.id=q.producto_id ORDER BY q.id DESC LIMIT 500")


class EstadoCot(BaseModel):
    estado: str


@router.put("/cotizaciones/{id_}/estado")
def estado_cotizacion(id_: int, data: EstadoCot, user=Depends(requiere(*VENDE))):
    permitido = {"borrador": ("enviada", "rechazada"), "enviada": ("aceptada", "rechazada")}
    with transaccion() as cur:
        q = uno(cur, "SELECT * FROM cotizaciones WHERE id=%s", (id_,), "Cotización", bloquear=True)
        if data.estado not in permitido.get(q["estado"], ()):
            error(f"No se puede pasar de «{q['estado']}» a «{data.estado}»")
        actualizar(cur, "cotizaciones", {"estado": data.estado}, id_)
    return {"ok": True}


class PedidoIn(BaseModel):
    producto_id: Optional[int] = None
    cotizacion_id: Optional[int] = None
    cantidad: Optional[int] = Field(None, gt=0, le=10_000_000)
    precio_unitario: Optional[float] = Field(None, ge=0)
    fecha_compromiso: date
    orden_cliente: str = Field("", max_length=60)


@router.post("/pedidos")
def crear_pedido(data: PedidoIn, user=Depends(requiere(*VENDE))):
    if data.fecha_compromiso < hoy():
        error("La fecha compromiso no puede estar en el pasado", 422)
    with transaccion() as cur:
        producto_id, cantidad, precio = data.producto_id, data.cantidad, data.precio_unitario
        if data.cotizacion_id:
            q = uno(cur, "SELECT * FROM cotizaciones WHERE id=%s", (data.cotizacion_id,), "Cotización", bloquear=True)
            if q["estado"] != "aceptada":
                error("Primero marca la cotización como aceptada")
            cur.execute("SELECT id FROM pedidos WHERE cotizacion_id=%s AND estado<>'cancelado'", (q["id"],))
            if cur.fetchone():
                error("Esa cotización ya tiene un pedido")
            producto_id, cantidad, precio = q["producto_id"], q["cantidad"], float(q["precio_unitario"])
        if not producto_id or not cantidad:
            error("Indica la caja y la cantidad, o elige una cotización aceptada", 422)
        p = uno(cur, "SELECT * FROM productos WHERE id=%s AND activo=1", (producto_id,), "Producto")
        if not p["aprobado"]:
            error("La ficha técnica no tiene la muestra aprobada por el cliente")
        f = folio(cur, "PED")
        id_ = insertar(cur, "pedidos", {
            "folio": f, "cliente_id": p["cliente_id"], "producto_id": p["id"], "cotizacion_id": data.cotizacion_id,
            "cantidad": cantidad, "precio_unitario": precio or 0, "fecha_compromiso": data.fecha_compromiso,
            "orden_cliente": data.orden_cliente.strip(), "usuario": user["username"]})
    return {"id": id_, "folio": f}


@router.get("/pedidos")
def pedidos(user=Depends(requiere("admin", "ventas", "visor", "planeacion", "almacen", "lider"))):
    filas = execute_read(
        "SELECT o.id, o.folio, cl.nombre AS cliente, CONCAT(p.codigo,' · ',p.nombre) AS producto, o.cantidad, "
        "o.embarcado, o.precio_unitario, o.orden_cliente, o.fecha_compromiso, o.estado, o.cliente_id FROM pedidos o "
        "JOIN clientes cl ON cl.id=o.cliente_id JOIN productos p ON p.id=o.producto_id ORDER BY o.id DESC LIMIT 500")
    for f in filas:
        f["atrasado"] = f["estado"] not in ("embarcado", "cancelado") and f["fecha_compromiso"] < hoy()
        if user["role"] not in VE_PRECIOS:
            f.pop("precio_unitario")
    return filas


@router.put("/pedidos/{id_}/cancelar")
def cancelar_pedido(id_: int, user=Depends(requiere(*VENDE))):
    with transaccion() as cur:
        p = uno(cur, "SELECT * FROM pedidos WHERE id=%s", (id_,), "Pedido", bloquear=True)
        cur.execute("SELECT COUNT(*) AS n FROM ordenes_produccion WHERE pedido_id=%s AND estado<>'cancelada'", (id_,))
        if cur.fetchone()["n"] or p["embarcado"]:
            error("El pedido ya tiene producción o embarques; cancela primero la orden de producción")
        actualizar(cur, "pedidos", {"estado": "cancelado"}, id_)
    return {"ok": True}
