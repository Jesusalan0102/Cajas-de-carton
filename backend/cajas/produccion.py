"""Órdenes de producción, surtido de material, planeación, operación en piso y paros."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from auth import verify_token
from cajas import calculo
from cajas.comun import actualizar, ahora, error, folio, hoy, insertar, uno
from cajas.roles import OFICINA, requiere
from db import execute_read, transaccion

router = APIRouter(prefix="/api/cajas", tags=["produccion"])
PLANEA = ("admin", "planeacion", "lider")
SURTE = ("admin", "almacen")
OPERA = ("admin", "lider", "tecnico")
MOTIVOS_PARO = {"preparacion": "Preparación / cambio", "falla": "Falla mecánica o eléctrica", "material": "Falta de material",
                "calidad": "Problema de calidad", "herramental": "Troquel o grabado", "personal": "Comida / personal",
                "otro": "Otro"}


class OpIn(BaseModel):
    pedido_id: int
    cantidad: Optional[int] = Field(None, gt=0, le=10_000_000)
    prioridad: int = Field(3, ge=1, le=5)
    merma_pct: float = Field(6, ge=0, le=50)
    ruta: Optional[list] = None


@router.post("/ordenes")
def crear_op(data: OpIn, user=Depends(requiere(*PLANEA))):
    with transaccion() as cur:
        ped = uno(cur, "SELECT * FROM pedidos WHERE id=%s", (data.pedido_id,), "Pedido", bloquear=True)
        if ped["estado"] in ("cancelado", "embarcado"):
            error("El pedido ya no admite producción")
        p = uno(cur, "SELECT * FROM productos WHERE id=%s", (ped["producto_id"],), "Producto")
        cur.execute("SELECT COALESCE(SUM(CASE WHEN estado='liberada' THEN liberadas ELSE cantidad END),0) AS n "
                    "FROM ordenes_produccion WHERE pedido_id=%s AND estado NOT IN ('cancelada','rechazada')", (ped["id"],))
        falta = ped["cantidad"] - int(cur.fetchone()["n"])
        cantidad = data.cantidad or falta
        if cantidad <= 0:
            error("El pedido ya está cubierto por órdenes de producción")

        materiales = {}
        principal = None
        if p["material_id"]:
            principal = uno(cur, "SELECT * FROM materiales WHERE id=%s", (p["material_id"],), "Material")
        cur.execute("SELECT material_id, consumo_por_caja FROM producto_materiales WHERE producto_id=%s", (p["id"],))
        lista = cur.fetchall()
        for linea in lista:
            materiales[linea["material_id"]] = round(float(linea["consumo_por_caja"]) * cantidad * (1 + data.merma_pct / 100), 3)
        # Con papel en rollo y lista de materiales capturada, la lista manda; si no, se calcula el material principal.
        if principal and principal["id"] not in materiales and not (principal["tipo"] == "papel" and lista):
            area = calculo.area_m2(float(p["lamina_largo_mm"]), float(p["lamina_ancho_mm"]))
            cajas_hoja = max(p["piezas_por_hoja"] or 1, 1)
            materiales[principal["id"]] = calculo.requerimiento_material(
                principal["unidad"], cantidad, area / cajas_hoja, float(principal["gramaje"] or 0), cajas_hoja, data.merma_pct)
        if not materiales:
            error("La ficha técnica no tiene materiales")

        ruta = data.ruta or calculo.ruta_sugerida(p["estilo"], p["tintas"] or 0, p["union_tipo"],
                                                  bool(principal and principal["tipo"] == "papel"))
        if not ruta or any(r not in calculo.PROCESOS for r in ruta):
            error("La ruta de procesos no es válida", 422)

        f = folio(cur, "OP")
        op_id = insertar(cur, "ordenes_produccion", {
            "folio": f, "pedido_id": ped["id"], "producto_id": p["id"], "cantidad": cantidad,
            "prioridad": data.prioridad, "usuario": user["username"]})
        for mid, req in materiales.items():
            insertar(cur, "op_materiales", {"op_id": op_id, "material_id": mid, "requerido": req})
        for i, proceso in enumerate(ruta, 1):
            insertar(cur, "op_operaciones", {"op_id": op_id, "secuencia": i, "proceso": proceso})
        if ped["estado"] == "confirmado":
            actualizar(cur, "pedidos", {"estado": "en_produccion"}, ped["id"])
    return {"id": op_id, "folio": f, "ruta": ruta}


@router.get("/ordenes")
def ordenes(user=Depends(requiere(*OFICINA))):
    return execute_read(
        "SELECT op.id, op.folio, pe.folio AS pedido, cl.nombre AS cliente, CONCAT(p.codigo,' · ',p.nombre) AS producto, "
        "op.cantidad, op.liberadas, op.prioridad, pe.fecha_compromiso, op.estado, "
        "(SELECT CONCAT(COUNT(CASE WHEN o.estado='terminada' THEN 1 END),'/',COUNT(*)) FROM op_operaciones o WHERE o.op_id=op.id) AS avance "
        "FROM ordenes_produccion op JOIN pedidos pe ON pe.id=op.pedido_id JOIN clientes cl ON cl.id=pe.cliente_id "
        "JOIN productos p ON p.id=op.producto_id ORDER BY op.id DESC LIMIT 500")


@router.get("/ordenes/{id_}")
def detalle_op(id_: int, user=Depends(requiere(*OFICINA))):
    op = execute_read("SELECT * FROM ordenes_produccion WHERE id=%s", (id_,))
    if not op:
        error("Orden no encontrada", 404)
    return {
        **op[0],
        "materiales": execute_read(
            "SELECT om.material_id, CONCAT(m.codigo,' · ',m.descripcion) AS material, m.unidad, om.requerido, om.surtido "
            "FROM op_materiales om JOIN materiales m ON m.id=om.material_id WHERE om.op_id=%s", (id_,)),
        "operaciones": execute_read(
            "SELECT o.id, o.secuencia, o.proceso, o.estado, ma.nombre AS maquina, o.operador, o.fecha_programada, o.turno, "
            "o.buenas, o.merma FROM op_operaciones o LEFT JOIN maquinas ma ON ma.id=o.maquina_id "
            "WHERE o.op_id=%s ORDER BY o.secuencia", (id_,)),
    }


@router.post("/ordenes/{id_}/surtir")
def surtir(id_: int, user=Depends(requiere(*SURTE))):
    """Entrega lo que falta, tomando primero los lotes liberados más antiguos. Puede quedar parcial."""
    with transaccion() as cur:
        op = uno(cur, "SELECT * FROM ordenes_produccion WHERE id=%s", (id_,), "Orden", bloquear=True)
        if op["estado"] not in ("planeada", "surtida", "en_proceso"):
            error("Esta orden ya no admite surtido")
        cur.execute("SELECT om.*, m.codigo FROM op_materiales om JOIN materiales m ON m.id=om.material_id "
                    "WHERE om.op_id=%s ORDER BY om.material_id", (id_,))
        faltantes, entregado = [], []
        for om in cur.fetchall():
            pendiente = round(float(om["requerido"]) - float(om["surtido"]), 3)
            if pendiente <= 0:
                continue
            cur.execute("SELECT * FROM lotes_material WHERE material_id=%s AND estado='liberado' AND disponible>0 "
                        "ORDER BY fecha, id FOR UPDATE", (om["material_id"],))
            total = 0.0
            for lote in cur.fetchall():
                toma = round(min(pendiente, float(lote["disponible"])), 3)
                if toma <= 0:
                    break
                actualizar(cur, "lotes_material", {"disponible": round(float(lote["disponible"]) - toma, 3)}, lote["id"])
                insertar(cur, "movimientos", {"material_id": om["material_id"], "lote_id": lote["id"], "tipo": "surtido",
                                              "cantidad": -toma, "op_id": id_, "usuario": user["username"], "fecha": ahora()})
                entregado.append({"lote": lote["folio"], "material": om["codigo"], "cantidad": toma})
                pendiente = round(pendiente - toma, 3)
                total += toma
            actualizar(cur, "op_materiales", {"surtido": round(float(om["surtido"]) + total, 3)}, om["id"])
            if pendiente > 0:
                faltantes.append({"material": om["codigo"], "falta": pendiente})
        if not faltantes and op["estado"] == "planeada":
            actualizar(cur, "ordenes_produccion", {"estado": "surtida"}, id_)
    return {"entregado": entregado, "faltantes": faltantes}


class DevolucionIn(BaseModel):
    lote_id: int
    cantidad: float = Field(gt=0, lt=1e9)


@router.post("/ordenes/{id_}/devolver")
def devolver(id_: int, data: DevolucionIn, user=Depends(requiere(*SURTE))):
    with transaccion() as cur:
        uno(cur, "SELECT id FROM ordenes_produccion WHERE id=%s", (id_,), "Orden", bloquear=True)
        lote = uno(cur, "SELECT * FROM lotes_material WHERE id=%s", (data.lote_id,), "Lote", bloquear=True)
        cur.execute("SELECT COALESCE(-SUM(cantidad),0) AS n FROM movimientos WHERE op_id=%s AND lote_id=%s", (id_, lote["id"]))
        if data.cantidad > float(cur.fetchone()["n"]) + 0.0005:
            error("No puedes devolver más de lo que se surtió de ese lote")
        actualizar(cur, "lotes_material", {"disponible": float(lote["disponible"]) + data.cantidad}, lote["id"])
        insertar(cur, "movimientos", {"material_id": lote["material_id"], "lote_id": lote["id"], "tipo": "devolucion",
                                      "cantidad": data.cantidad, "op_id": id_, "usuario": user["username"], "fecha": ahora()})
        cur.execute("UPDATE op_materiales SET surtido=GREATEST(surtido-%s,0) WHERE op_id=%s AND material_id=%s",
                    (data.cantidad, id_, lote["material_id"]))
    return {"ok": True}


@router.put("/ordenes/{id_}/cancelar")
def cancelar_op(id_: int, user=Depends(requiere(*PLANEA))):
    with transaccion() as cur:
        op = uno(cur, "SELECT * FROM ordenes_produccion WHERE id=%s", (id_,), "Orden", bloquear=True)
        if op["estado"] not in ("planeada", "surtida"):
            error("Solo se cancelan órdenes que no han empezado")
        cur.execute("SELECT COALESCE(SUM(surtido),0) AS n FROM op_materiales WHERE op_id=%s", (id_,))
        if float(cur.fetchone()["n"]) > 0:
            error("Primero devuelve al almacén el material surtido")
        actualizar(cur, "ordenes_produccion", {"estado": "cancelada"}, id_)
        cur.execute("SELECT COUNT(*) AS n FROM ordenes_produccion WHERE pedido_id=%s AND estado<>'cancelada'", (op["pedido_id"],))
        if not cur.fetchone()["n"]:
            cur.execute("UPDATE pedidos SET estado='confirmado' WHERE id=%s AND estado='en_produccion'", (op["pedido_id"],))
    return {"ok": True}


# ── planeación ──
SQL_OPERACIONES = (
    "SELECT o.id, op.id AS op_id, op.folio AS op, CONCAT(p.codigo,' · ',p.nombre) AS producto, op.cantidad, op.prioridad, "
    "pe.fecha_compromiso, o.secuencia, o.proceso, o.maquina_id, ma.nombre AS maquina, o.operador, o.fecha_programada, "
    "o.turno, o.estado, o.buenas, o.merma, p.piezas_atado, "
    "(SELECT a.buenas FROM op_operaciones a WHERE a.op_id=o.op_id AND a.secuencia=o.secuencia-1) AS recibidas, "
    "(SELECT a.estado FROM op_operaciones a WHERE a.op_id=o.op_id AND a.secuencia=o.secuencia-1) AS anterior "
    "FROM op_operaciones o JOIN ordenes_produccion op ON op.id=o.op_id JOIN pedidos pe ON pe.id=op.pedido_id "
    "JOIN productos p ON p.id=op.producto_id LEFT JOIN maquinas ma ON ma.id=o.maquina_id ")
ACTIVAS = "o.estado<>'terminada' AND op.estado IN ('planeada','surtida','en_proceso') "
ORDEN = "ORDER BY (o.estado='en_proceso') DESC, o.fecha_programada IS NULL, o.fecha_programada, op.prioridad, pe.fecha_compromiso, o.secuencia"


@router.get("/planeacion")
def planeacion(user=Depends(requiere(*OFICINA))):
    return execute_read(SQL_OPERACIONES + "WHERE " + ACTIVAS + ORDEN + " LIMIT 500")


class ProgramaIn(BaseModel):
    maquina_id: Optional[int] = None
    operador: Optional[str] = Field(None, max_length=80)
    fecha_programada: Optional[date] = None
    turno: Optional[str] = Field(None, max_length=10)


@router.put("/operaciones/{id_}/programar")
def programar(id_: int, data: ProgramaIn, user=Depends(requiere(*PLANEA))):
    with transaccion() as cur:
        o = uno(cur, "SELECT * FROM op_operaciones WHERE id=%s", (id_,), "Operación", bloquear=True)
        if o["estado"] == "terminada":
            error("La operación ya terminó")
        cambios = data.model_dump(exclude_unset=True)
        if cambios.get("maquina_id"):
            m = uno(cur, "SELECT * FROM maquinas WHERE id=%s AND activo=1", (cambios["maquina_id"],), "Máquina")
            if o["proceso"] != "retrabajo" and m["proceso"] != o["proceso"]:
                error(f"La máquina {m['nombre']} no hace «{calculo.PROCESOS[o['proceso']]}»")
        if cambios.get("operador"):
            uno(cur, "SELECT id FROM users WHERE username=%s AND role IN ('tecnico','lider')", (cambios["operador"],), "Operador")
        if cambios:
            actualizar(cur, "op_operaciones", cambios, id_)
    return {"ok": True}


@router.get("/operadores")
def operadores(user=Depends(requiere(*OFICINA))):
    return execute_read("SELECT username, COALESCE(nombre_completo, username) AS nombre FROM users "
                        "WHERE role IN ('tecnico','lider') ORDER BY nombre")


@router.get("/mis-operaciones")
def mis_operaciones(user=Depends(requiere(*OPERA))):
    """Lo asignado al operador, más lo que aún no tiene operador."""
    return execute_read(SQL_OPERACIONES + "WHERE " + ACTIVAS + "AND (o.operador=%s OR o.operador IS NULL) " + ORDEN + " LIMIT 100",
                        (user["username"],))


def _operacion_propia(cur, id_: int, user: dict) -> tuple:
    fila = uno(cur, "SELECT op_id FROM op_operaciones WHERE id=%s", (id_,), "Operación")
    op = uno(cur, "SELECT * FROM ordenes_produccion WHERE id=%s", (fila["op_id"],), "Orden", bloquear=True)
    o = uno(cur, "SELECT * FROM op_operaciones WHERE id=%s", (id_,), "Operación", bloquear=True)
    if user["role"] == "tecnico" and o["operador"] not in (None, user["username"]):
        error("Esta operación está asignada a otra persona", 403)
    return op, o


class InicioIn(BaseModel):
    maquina_id: Optional[int] = None


@router.post("/operaciones/{id_}/iniciar")
def iniciar(id_: int, data: InicioIn, user=Depends(requiere(*OPERA))):
    with transaccion() as cur:
        op, o = _operacion_propia(cur, id_, user)
        if o["estado"] not in ("pendiente", "pausada"):
            error("La operación no se puede iniciar en su estado actual")
        if op["estado"] not in ("planeada", "surtida", "en_proceso"):
            error("La orden no está abierta")
        if o["secuencia"] == 1:
            cur.execute("SELECT COUNT(*) AS n FROM op_materiales WHERE op_id=%s AND surtido < requerido - 0.0005", (op["id"],))
            if cur.fetchone()["n"]:
                error("Almacén todavía no surte todo el material de esta orden")
        else:
            previa = uno(cur, "SELECT estado FROM op_operaciones WHERE op_id=%s AND secuencia=%s", (op["id"], o["secuencia"] - 1))
            if previa["estado"] != "terminada":
                error("Falta terminar el proceso anterior")
        maquina_id = data.maquina_id or o["maquina_id"]
        if not maquina_id:
            error("Elige la máquina")
        m = uno(cur, "SELECT * FROM maquinas WHERE id=%s AND activo=1", (maquina_id,), "Máquina", bloquear=True)
        if o["proceso"] != "retrabajo" and m["proceso"] != o["proceso"]:
            error("La máquina no corresponde a este proceso")
        cur.execute("SELECT COUNT(*) AS n FROM op_operaciones WHERE maquina_id=%s AND estado IN ('en_proceso','pausada') AND id<>%s",
                    (maquina_id, id_))
        if cur.fetchone()["n"]:
            error("La máquina está ocupada con otra orden")
        cur.execute("UPDATE paros SET fin=%s WHERE operacion_id=%s AND fin IS NULL", (ahora(), id_))
        actualizar(cur, "op_operaciones", {"estado": "en_proceso", "maquina_id": maquina_id,
                                           "operador": o["operador"] or user["username"], "inicio": o["inicio"] or ahora()}, id_)
        actualizar(cur, "ordenes_produccion", {"estado": "en_proceso"}, op["id"])
    return {"ok": True}


class ParoIn(BaseModel):
    motivo: str
    detalle: str = Field("", max_length=255)


@router.post("/operaciones/{id_}/pausar")
def pausar(id_: int, data: ParoIn, user=Depends(requiere(*OPERA))):
    if data.motivo not in MOTIVOS_PARO:
        error("Motivo de paro inválido", 422)
    with transaccion() as cur:
        _, o = _operacion_propia(cur, id_, user)
        if o["estado"] != "en_proceso":
            error("La operación no está corriendo")
        insertar(cur, "paros", {"maquina_id": o["maquina_id"], "operacion_id": id_, "motivo": data.motivo,
                                "detalle": data.detalle, "usuario": user["username"], "inicio": ahora()})
        actualizar(cur, "op_operaciones", {"estado": "pausada"}, id_)
    return {"ok": True}


class TerminarIn(BaseModel):
    buenas: int = Field(ge=0, le=20_000_000)
    merma: int = Field(0, ge=0, le=20_000_000)


@router.post("/operaciones/{id_}/terminar")
def terminar(id_: int, data: TerminarIn, user=Depends(requiere(*OPERA))):
    with transaccion() as cur:
        op, o = _operacion_propia(cur, id_, user)
        if o["estado"] != "en_proceso":
            error("Primero inicia la operación")
        cur.execute("SELECT COUNT(*) AS n FROM adjuntos WHERE entidad='operacion' AND entidad_id=%s", (id_,))
        if not cur.fetchone()["n"]:
            error("Sube una foto de evidencia antes de terminar")
        total = data.buenas + data.merma
        if total <= 0:
            error("Captura las piezas producidas", 422)
        if o["secuencia"] > 1:
            previa = uno(cur, "SELECT buenas FROM op_operaciones WHERE op_id=%s AND secuencia=%s", (op["id"], o["secuencia"] - 1))
            if total > previa["buenas"]:
                error(f"Buenas + merma ({total}) supera las {previa['buenas']} piezas que dejó el proceso anterior")
        elif total > op["cantidad"] * 1.5:
            error("La cantidad es demasiado alta para esta orden; revisa la captura", 422)
        actualizar(cur, "op_operaciones", {"estado": "terminada", "buenas": data.buenas, "merma": data.merma, "fin": ahora()}, id_)
        if o["proceso"] in ("suaje", "impresion"):
            columna = "troquel_id" if o["proceso"] == "suaje" else "grabado_id"
            cur.execute(f"UPDATE herramentales SET golpes=golpes+%s WHERE id=(SELECT {columna} FROM productos WHERE id=%s)",
                        (total, op["producto_id"]))
        cur.execute("SELECT COUNT(*) AS n FROM op_operaciones WHERE op_id=%s AND estado<>'terminada'", (op["id"],))
        if not cur.fetchone()["n"]:
            actualizar(cur, "ordenes_produccion", {"estado": "en_calidad"}, op["id"])
    return {"ok": True}


@router.get("/paros")
def paros(user=Depends(requiere(*OFICINA))):
    return execute_read(
        "SELECT p.id, ma.nombre AS maquina, op.folio AS op, p.motivo, p.detalle, p.usuario, p.inicio, p.fin, "
        "TIMESTAMPDIFF(MINUTE, p.inicio, COALESCE(p.fin, %s)) AS minutos FROM paros p JOIN maquinas ma ON ma.id=p.maquina_id "
        "LEFT JOIN op_operaciones o ON o.id=p.operacion_id LEFT JOIN ordenes_produccion op ON op.id=o.op_id "
        "ORDER BY p.id DESC LIMIT 300", (ahora(),))


@router.get("/listas-piso")
def listas_piso(user=Depends(verify_token)):
    """Lo mínimo que necesita un operador: máquinas y motivos de paro."""
    return {"maquinas": execute_read("SELECT id, codigo, nombre, proceso FROM maquinas WHERE activo=1 ORDER BY codigo"),
            "motivos": MOTIVOS_PARO}
