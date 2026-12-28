"""Producto terminado, embarques y entregas."""
from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from cajas.comun import actualizar, ahora, error, folio, hoy, insertar, uno
from cajas.roles import OFICINA, requiere
from db import execute_read, transaccion

router = APIRouter(prefix="/api/cajas", tags=["embarques"])
EMBARCA = ("admin", "almacen")


@router.get("/producto-terminado")
def producto_terminado(user=Depends(requiere(*OFICINA))):
    return execute_read(
        "SELECT pe.id AS pedido_id, pe.folio AS pedido, pe.cliente_id, cl.nombre AS cliente, "
        "CONCAT(p.codigo,' · ',p.nombre) AS producto, SUM(m.cantidad) AS existencia, pe.fecha_compromiso, p.piezas_atado "
        "FROM pt_movimientos m JOIN pedidos pe ON pe.id=m.pedido_id JOIN clientes cl ON cl.id=pe.cliente_id "
        "JOIN productos p ON p.id=m.producto_id GROUP BY pe.id, pe.folio, pe.cliente_id, cl.nombre, p.codigo, p.nombre, "
        "pe.fecha_compromiso, p.piezas_atado HAVING SUM(m.cantidad)>0 ORDER BY pe.fecha_compromiso")


class Linea(BaseModel):
    pedido_id: int
    cantidad: int = Field(gt=0, le=10_000_000)


class EmbarqueIn(BaseModel):
    fecha: date
    lineas: list[Linea] = Field(min_length=1, max_length=50)
    transporte: str = Field("", max_length=100)
    chofer: str = Field("", max_length=100)
    placas: str = Field("", max_length=20)


def _estado_pedido(cur, ped_id: int):
    cur.execute("SELECT cantidad, embarcado FROM pedidos WHERE id=%s", (ped_id,))
    p = cur.fetchone()
    cur.execute("SELECT COALESCE(SUM(cantidad),0) AS n FROM pt_movimientos WHERE pedido_id=%s", (ped_id,))
    pt = int(cur.fetchone()["n"])
    if p["embarcado"] >= p["cantidad"]:
        estado = "embarcado"
    elif pt >= p["cantidad"] - p["embarcado"]:
        estado = "listo"
    elif p["embarcado"]:
        estado = "parcial"
    else:
        estado = "en_produccion"
    actualizar(cur, "pedidos", {"estado": estado}, ped_id)


@router.post("/embarques")
def crear(data: EmbarqueIn, user=Depends(requiere(*EMBARCA))):
    cantidades = {}
    for linea in data.lineas:
        cantidades[linea.pedido_id] = cantidades.get(linea.pedido_id, 0) + linea.cantidad
    with transaccion() as cur:
        pedidos = [uno(cur, "SELECT * FROM pedidos WHERE id=%s", (i,), "Pedido", bloquear=True) for i in sorted(cantidades)]
        if len({p["cliente_id"] for p in pedidos}) != 1:
            error("Un embarque es para un solo cliente")
        for p in pedidos:
            cur.execute("SELECT COALESCE(SUM(cantidad),0) AS n FROM pt_movimientos WHERE pedido_id=%s", (p["id"],))
            existencia = int(cur.fetchone()["n"])
            if cantidades[p["id"]] > existencia:
                error(f"{p['folio']}: solo hay {existencia} piezas liberadas en almacén")
        f = folio(cur, "EMB")
        id_ = insertar(cur, "embarques", {"folio": f, "cliente_id": pedidos[0]["cliente_id"], "fecha": data.fecha,
                                          "transporte": data.transporte, "chofer": data.chofer, "placas": data.placas,
                                          "usuario": user["username"]})
        for p in pedidos:
            n = cantidades[p["id"]]
            insertar(cur, "embarque_lineas", {"embarque_id": id_, "pedido_id": p["id"], "cantidad": n})
            insertar(cur, "pt_movimientos", {"pedido_id": p["id"], "producto_id": p["producto_id"], "embarque_id": id_,
                                             "cantidad": -n, "usuario": user["username"], "fecha": ahora()})
            actualizar(cur, "pedidos", {"embarcado": p["embarcado"] + n}, p["id"])
            _estado_pedido(cur, p["id"])
    return {"id": id_, "folio": f}


@router.get("/embarques")
def listar(user=Depends(requiere(*OFICINA))):
    return execute_read(
        "SELECT e.id, e.folio, cl.nombre AS cliente, e.fecha, e.transporte, e.chofer, e.placas, e.estado, e.recibio, "
        "(SELECT SUM(l.cantidad) FROM embarque_lineas l WHERE l.embarque_id=e.id) AS piezas FROM embarques e "
        "JOIN clientes cl ON cl.id=e.cliente_id ORDER BY e.id DESC LIMIT 300")


@router.get("/embarques/{id_}")
def remision(id_: int, user=Depends(requiere(*OFICINA))):
    e = execute_read("SELECT e.*, cl.nombre AS cliente, cl.direccion, cl.rfc FROM embarques e "
                     "JOIN clientes cl ON cl.id=e.cliente_id WHERE e.id=%s", (id_,))
    if not e:
        error("Embarque no encontrado", 404)
    lineas = execute_read(
        "SELECT pe.folio AS pedido, pe.orden_cliente, p.codigo, p.nombre, l.cantidad, p.piezas_atado FROM embarque_lineas l "
        "JOIN pedidos pe ON pe.id=l.pedido_id JOIN productos p ON p.id=pe.producto_id WHERE l.embarque_id=%s", (id_,))
    return {**e[0], "lineas": lineas}


class EstadoEmb(BaseModel):
    estado: str
    recibio: str = Field("", max_length=100)


@router.put("/embarques/{id_}/estado")
def cambiar_estado(id_: int, data: EstadoEmb, user=Depends(requiere(*EMBARCA))):
    permitido = {"preparado": ("en_ruta", "cancelado"), "en_ruta": ("entregado", "cancelado")}
    with transaccion() as cur:
        e = uno(cur, "SELECT * FROM embarques WHERE id=%s", (id_,), "Embarque", bloquear=True)
        if data.estado not in permitido.get(e["estado"], ()):
            error(f"No se puede pasar de «{e['estado']}» a «{data.estado}»")
        cambios = {"estado": data.estado}
        if data.estado == "entregado":
            if not data.recibio.strip():
                error("Captura quién recibió", 422)
            cambios.update(recibio=data.recibio.strip(), entregado_en=ahora())
        actualizar(cur, "embarques", cambios, id_)
        if data.estado == "cancelado":
            cur.execute("SELECT * FROM embarque_lineas WHERE embarque_id=%s ORDER BY pedido_id", (id_,))
            for linea in cur.fetchall():
                p = uno(cur, "SELECT * FROM pedidos WHERE id=%s", (linea["pedido_id"],), "Pedido", bloquear=True)
                insertar(cur, "pt_movimientos", {"pedido_id": p["id"], "producto_id": p["producto_id"], "embarque_id": id_,
                                                 "cantidad": linea["cantidad"], "usuario": user["username"], "fecha": ahora()})
                actualizar(cur, "pedidos", {"embarcado": p["embarcado"] - linea["cantidad"]}, p["id"])
                _estado_pedido(cur, p["id"])
    return {"ok": True}
