"""Inspección de recepción, de proceso y final; no conformidades y fotos."""
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from auth import verify_token
from cajas.comun import actualizar, ahora, error, folio, insertar, uno
from cajas.roles import OFICINA, requiere
from db import execute_read, execute_write_with_id, transaccion

router = APIRouter(prefix="/api/cajas", tags=["calidad"])
INSPECCIONA = ("admin", "calidad")
MAX_FOTO = 4 * 1024 * 1024
FIRMAS = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG": "image/png", b"RIFF": "image/webp"}


class InspeccionIn(BaseModel):
    tipo: str
    op_id: Optional[int] = None
    lote_id: Optional[int] = None
    resultado: str
    gramaje: Optional[float] = Field(None, ge=0, lt=1e5)
    humedad: Optional[float] = Field(None, ge=0, le=100)
    ect: Optional[float] = Field(None, ge=0, lt=1000)
    bct_kgf: Optional[float] = Field(None, ge=0, lt=1e6)
    medidas_ok: Optional[bool] = None
    impresion_ok: Optional[bool] = None
    union_ok: Optional[bool] = None
    notas: str = Field("", max_length=2000)


def _entrada_pt(cur, op: dict, piezas: int, usuario: str):
    insertar(cur, "pt_movimientos", {"pedido_id": op["pedido_id"], "producto_id": op["producto_id"], "op_id": op["id"],
                                     "cantidad": piezas, "usuario": usuario, "fecha": ahora()})
    actualizar(cur, "ordenes_produccion", {"estado": "liberada", "liberadas": piezas}, op["id"])
    cur.execute("SELECT cantidad, embarcado, estado FROM pedidos WHERE id=%s FOR UPDATE", (op["pedido_id"],))
    ped = cur.fetchone()
    cur.execute("SELECT COALESCE(SUM(cantidad),0) AS n FROM pt_movimientos WHERE pedido_id=%s", (op["pedido_id"],))
    if int(cur.fetchone()["n"]) >= ped["cantidad"] - ped["embarcado"] and ped["estado"] == "en_produccion":
        actualizar(cur, "pedidos", {"estado": "listo"}, op["pedido_id"])


def _piezas_finales(cur, op_id: int) -> int:
    cur.execute("SELECT buenas FROM op_operaciones WHERE op_id=%s ORDER BY secuencia DESC LIMIT 1", (op_id,))
    fila = cur.fetchone()
    return fila["buenas"] if fila else 0


def _nc(cur, descripcion: str, usuario: str, op_id=None, lote_id=None) -> str:
    f = folio(cur, "NC")
    insertar(cur, "no_conformidades", {"folio": f, "op_id": op_id, "lote_id": lote_id,
                                       "descripcion": descripcion, "usuario": usuario})
    return f


@router.post("/inspecciones")
def inspeccionar(data: InspeccionIn, user=Depends(requiere(*INSPECCIONA))):
    if data.tipo not in ("recepcion", "proceso", "final") or data.resultado not in ("aprobado", "rechazado"):
        error("Tipo o resultado inválido", 422)
    if data.resultado == "rechazado" and len(data.notas.strip()) < 4:
        error("Explica en las notas por qué se rechaza", 422)
    datos = data.model_dump()
    nc = None
    with transaccion() as cur:
        if data.tipo == "recepcion":
            if not data.lote_id:
                error("Elige el lote", 422)
            lote = uno(cur, "SELECT * FROM lotes_material WHERE id=%s", (data.lote_id,), "Lote", bloquear=True)
            if lote["estado"] != "cuarentena":
                error("El lote ya fue dictaminado")
            actualizar(cur, "lotes_material", {"estado": "liberado" if data.resultado == "aprobado" else "rechazado"}, lote["id"])
            datos["op_id"] = None
            if data.resultado == "rechazado":
                nc = _nc(cur, f"Recepción rechazada {lote['folio']}: {data.notas}", user["username"], lote_id=lote["id"])
        else:
            if not data.op_id:
                error("Elige la orden de producción", 422)
            op = uno(cur, "SELECT * FROM ordenes_produccion WHERE id=%s", (data.op_id,), "Orden", bloquear=True)
            datos["lote_id"] = None
            if data.tipo == "final":
                if op["estado"] != "en_calidad":
                    error("La orden no está esperando inspección final")
                if data.resultado == "aprobado":
                    _entrada_pt(cur, op, _piezas_finales(cur, op["id"]), user["username"])
                else:
                    actualizar(cur, "ordenes_produccion", {"estado": "rechazada"}, op["id"])
            if data.resultado == "rechazado":
                nc = _nc(cur, f"Inspección {data.tipo} rechazada {op['folio']}: {data.notas}", user["username"], op_id=op["id"])
        id_ = insertar(cur, "inspecciones", {**datos, "inspector": user["username"], "fecha": ahora()})
    return {"id": id_, "no_conformidad": nc}


@router.get("/calidad/pendientes")
def pendientes(user=Depends(requiere(*OFICINA))):
    return {
        "lotes": execute_read(
            "SELECT l.id, l.folio, CONCAT(m.codigo,' · ',m.descripcion) AS material, l.cantidad_inicial, m.unidad, l.lote_proveedor "
            "FROM lotes_material l JOIN materiales m ON m.id=l.material_id WHERE l.estado='cuarentena' ORDER BY l.id"),
        "ordenes": execute_read(
            "SELECT op.id, op.folio, CONCAT(p.codigo,' · ',p.nombre) AS producto, op.cantidad, op.estado, "
            "(SELECT o.buenas FROM op_operaciones o WHERE o.op_id=op.id ORDER BY o.secuencia DESC LIMIT 1) AS piezas "
            "FROM ordenes_produccion op JOIN productos p ON p.id=op.producto_id "
            "WHERE op.estado IN ('en_proceso','en_calidad') ORDER BY (op.estado='en_calidad') DESC, op.id"),
    }


@router.get("/inspecciones")
def inspecciones(user=Depends(requiere(*OFICINA))):
    return execute_read(
        "SELECT i.id, i.fecha, i.tipo, op.folio AS op, l.folio AS lote, i.resultado, i.gramaje, i.humedad, i.ect, i.bct_kgf, "
        "i.inspector, i.notas FROM inspecciones i LEFT JOIN ordenes_produccion op ON op.id=i.op_id "
        "LEFT JOIN lotes_material l ON l.id=i.lote_id ORDER BY i.id DESC LIMIT 300")


@router.get("/no-conformidades")
def no_conformidades(user=Depends(requiere(*OFICINA))):
    return execute_read(
        "SELECT n.id, n.folio, op.folio AS op, l.folio AS lote, n.descripcion, n.disposicion, n.estado, n.usuario, n.creado_en, "
        "op.estado AS op_estado FROM no_conformidades n LEFT JOIN ordenes_produccion op ON op.id=n.op_id "
        "LEFT JOIN lotes_material l ON l.id=n.lote_id ORDER BY (n.estado='abierta') DESC, n.id DESC LIMIT 300")


class NcIn(BaseModel):
    descripcion: str = Field(min_length=4, max_length=2000)
    op_id: Optional[int] = None


@router.post("/no-conformidades")
def levantar_nc(data: NcIn, user=Depends(requiere("admin", "calidad", "lider", "tecnico"))):
    with transaccion() as cur:
        if data.op_id:
            uno(cur, "SELECT id FROM ordenes_produccion WHERE id=%s", (data.op_id,), "Orden")
        return {"folio": _nc(cur, data.descripcion, user["username"], op_id=data.op_id)}


class DisposicionIn(BaseModel):
    disposicion: str


@router.post("/no-conformidades/{id_}/disposicion")
def disposicion(id_: int, data: DisposicionIn, user=Depends(requiere(*INSPECCIONA))):
    if data.disposicion not in ("retrabajo", "desecho", "concesion", "devolucion", "correccion"):
        error("Disposición inválida", 422)
    with transaccion() as cur:
        nc = uno(cur, "SELECT * FROM no_conformidades WHERE id=%s", (id_,), "No conformidad", bloquear=True)
        if nc["estado"] != "abierta":
            error("Ya está cerrada")
        if nc["op_id"]:
            op = uno(cur, "SELECT * FROM ordenes_produccion WHERE id=%s", (nc["op_id"],), "Orden", bloquear=True)
            if op["estado"] == "rechazada":
                if data.disposicion == "retrabajo":
                    cur.execute("SELECT MAX(secuencia) AS n FROM op_operaciones WHERE op_id=%s", (op["id"],))
                    insertar(cur, "op_operaciones", {"op_id": op["id"], "secuencia": cur.fetchone()["n"] + 1, "proceso": "retrabajo"})
                    actualizar(cur, "ordenes_produccion", {"estado": "en_proceso"}, op["id"])
                elif data.disposicion == "concesion":
                    _entrada_pt(cur, op, _piezas_finales(cur, op["id"]), user["username"])
                elif data.disposicion != "desecho":
                    error("Para una orden rechazada elige retrabajo, desecho o concesión", 422)
        actualizar(cur, "no_conformidades", {"disposicion": data.disposicion, "estado": "cerrada", "cerrada_en": ahora()}, id_)
    return {"ok": True}


@router.post("/adjuntos")
def subir_foto(entidad: str = Form(...), entidad_id: int = Form(...), archivo: UploadFile = File(...),
               user=Depends(verify_token)):
    if user["role"] == "visor":
        error("Tu rol es de solo lectura", 403)
    if entidad not in ("tarea", "operacion", "orden", "nc", "producto", "embarque"):
        error("Destino inválido", 422)
    if user["role"] == "tecnico" and entidad in ("tarea", "operacion"):
        sql = ("SELECT asignado AS u FROM tareas WHERE id=%s" if entidad == "tarea"
               else "SELECT operador AS u FROM op_operaciones WHERE id=%s")
        fila = execute_read(sql, (entidad_id,))
        if not fila or fila[0]["u"] not in (None, user["username"]):
            error("Está asignada a otra persona", 403)
    contenido = archivo.file.read(MAX_FOTO + 1)
    if len(contenido) > MAX_FOTO:
        error("La foto pesa más de 4 MB", 413)
    mime = next((m for firma, m in FIRMAS.items() if contenido.startswith(firma)), None)
    if not mime:
        error("Solo se aceptan fotos JPG, PNG o WebP", 422)
    id_ = execute_write_with_id(
        "INSERT INTO adjuntos (entidad, entidad_id, nombre, mime, contenido, usuario) VALUES (%s,%s,%s,%s,%s,%s)",
        (entidad, entidad_id, (archivo.filename or "foto")[:150], mime, contenido, user["username"]))
    return {"id": id_}


@router.get("/adjuntos/{entidad}/{entidad_id}")
def fotos(entidad: str, entidad_id: int, user=Depends(verify_token)):
    return execute_read("SELECT id, nombre, usuario, creado_en FROM adjuntos WHERE entidad=%s AND entidad_id=%s ORDER BY id",
                        (entidad, entidad_id))


@router.get("/adjunto/{id_}")
def foto(id_: int, user=Depends(verify_token)):
    f = execute_read("SELECT mime, contenido FROM adjuntos WHERE id=%s", (id_,))
    if not f:
        error("Foto no encontrada", 404)
    return Response(f[0]["contenido"], media_type=f[0]["mime"], headers={"X-Content-Type-Options": "nosniff"})
