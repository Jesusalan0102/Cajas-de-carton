"""Tablero de indicadores, trazabilidad y exportación a Excel."""
import io
from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from cajas import almacen, calidad, comercial, embarques, mantenimiento, produccion
from cajas.comun import error, hoy
from cajas.roles import OFICINA, requiere
from db import execute_read

router = APIRouter(prefix="/api/cajas", tags=["reportes"])


def pct(a, b):
    return round(100 * a / b, 1) if b else None


def oee(corrida_min: float, paro_min: float, buenas: int, merma: int, velocidad_hora: int) -> dict:
    """OEE = disponibilidad × rendimiento × calidad. `corrida_min` incluye los paros."""
    operando = max(corrida_min - paro_min, 0)
    total = buenas + merma
    disp = operando / corrida_min if corrida_min else 0
    rend = min(total / (velocidad_hora * operando / 60), 1) if velocidad_hora and operando else 0
    cal = buenas / total if total else 0
    return {"disponibilidad": round(disp * 100, 1), "rendimiento": round(rend * 100, 1),
            "calidad": round(cal * 100, 1), "oee": round(disp * rend * cal * 100, 1)}


@router.get("/tablero")
def tablero(dias: int = Query(30, ge=1, le=365), user=Depends(requiere(*OFICINA))):
    desde = hoy() - timedelta(days=dias - 1)
    pedidos = execute_read("SELECT estado, fecha_compromiso FROM pedidos WHERE estado<>'cancelado'")
    abiertos = [p for p in pedidos if p["estado"] != "embarcado"]
    entregas = execute_read(
        "SELECT p.id, p.fecha_compromiso, MAX(e.fecha) AS ultimo FROM pedidos p JOIN embarque_lineas l ON l.pedido_id=p.id "
        "JOIN embarques e ON e.id=l.embarque_id AND e.estado<>'cancelado' WHERE p.estado='embarcado' "
        "GROUP BY p.id, p.fecha_compromiso HAVING MAX(e.fecha)>=%s", (desde,))
    maquinas = execute_read(
        "SELECT ma.id, ma.nombre, ma.velocidad_hora, SUM(o.buenas) AS buenas, SUM(o.merma) AS merma, "
        "SUM(TIMESTAMPDIFF(SECOND,o.inicio,o.fin))/60 AS corrida, "
        "SUM((SELECT COALESCE(SUM(TIMESTAMPDIFF(SECOND,pa.inicio,COALESCE(pa.fin,o.fin))),0) FROM paros pa "
        "     WHERE pa.operacion_id=o.id))/60 AS paro "
        "FROM op_operaciones o JOIN maquinas ma ON ma.id=o.maquina_id WHERE o.estado='terminada' AND o.fin>=%s "
        "GROUP BY ma.id, ma.nombre, ma.velocidad_hora ORDER BY ma.nombre", (desde,))
    por_maquina = []
    for m in maquinas:
        buenas, merma = int(m["buenas"] or 0), int(m["merma"] or 0)
        por_maquina.append({"maquina": m["nombre"], "buenas": buenas, "merma": merma,
                            "merma_pct": pct(merma, buenas + merma),
                            **oee(float(m["corrida"] or 0), float(m["paro"] or 0), buenas, merma, m["velocidad_hora"] or 0)})
    total_b = sum(m["buenas"] for m in por_maquina)
    total_m = sum(m["merma"] for m in por_maquina)
    paros = execute_read(
        "SELECT motivo, SUM(TIMESTAMPDIFF(MINUTE,inicio,COALESCE(fin,inicio))) AS minutos FROM paros WHERE inicio>=%s "
        "GROUP BY motivo ORDER BY minutos DESC", (desde,))
    return {
        "pedidos_abiertos": len(abiertos),
        "pedidos_atrasados": sum(1 for p in abiertos if p["fecha_compromiso"] < hoy()),
        "entregas_a_tiempo_pct": pct(sum(1 for e in entregas if e["ultimo"] <= e["fecha_compromiso"]), len(entregas)),
        "merma_pct": pct(total_m, total_b + total_m),
        "ordenes": {r["estado"]: r["n"] for r in execute_read("SELECT estado, COUNT(*) AS n FROM ordenes_produccion GROUP BY estado")},
        "materiales_por_pedir": [f for f in almacen.existencias(user) if f["pedir"]],
        "nc_abiertas": execute_read("SELECT COUNT(*) AS n FROM no_conformidades WHERE estado='abierta'")[0]["n"],
        "mtto_abiertos": execute_read("SELECT COUNT(*) AS n FROM mantenimientos WHERE estado='abierta'")[0]["n"],
        "herramentales_por_cambiar": execute_read(
            "SELECT codigo, golpes, vida_util FROM herramentales WHERE activo=1 AND vida_util>0 AND golpes>=vida_util*0.9"),
        "maquinas": por_maquina,
        "paros": [{"motivo": produccion.MOTIVOS_PARO.get(p["motivo"], p["motivo"]), "minutos": int(p["minutos"] or 0)} for p in paros],
    }


@router.get("/trazabilidad")
def trazabilidad(folio: str = Query(..., min_length=3, max_length=20), user=Depends(requiere(*OFICINA))):
    """Desde una OP, un lote de materia prima o un embarque, toda la historia relacionada."""
    f = folio.strip().upper()
    if f.startswith("LOT-"):
        ops = execute_read("SELECT DISTINCT m.op_id AS id FROM movimientos m JOIN lotes_material l ON l.id=m.lote_id "
                           "WHERE l.folio=%s AND m.op_id IS NOT NULL", (f,))
    elif f.startswith("EMB-"):
        ops = execute_read("SELECT DISTINCT p.op_id AS id FROM embarques e JOIN embarque_lineas l ON l.embarque_id=e.id "
                           "JOIN pt_movimientos p ON p.pedido_id=l.pedido_id AND p.op_id IS NOT NULL WHERE e.folio=%s", (f,))
    else:
        ops = execute_read("SELECT id FROM ordenes_produccion WHERE folio=%s", (f,))
    if not ops:
        error("No hay órdenes relacionadas con ese folio", 404)
    salida = []
    for op_id in [o["id"] for o in ops]:
        cab = execute_read(
            "SELECT op.folio, op.cantidad, op.liberadas, op.estado, pe.folio AS pedido, pe.id AS pedido_id, cl.nombre AS cliente, "
            "CONCAT(p.codigo,' · ',p.nombre,' rev. ',p.revision) AS producto FROM ordenes_produccion op "
            "JOIN pedidos pe ON pe.id=op.pedido_id JOIN clientes cl ON cl.id=pe.cliente_id JOIN productos p ON p.id=op.producto_id "
            "WHERE op.id=%s", (op_id,))[0]
        detalle = produccion.detalle_op(op_id, user)
        cab["procesos"] = detalle["operaciones"]
        cab["lotes"] = execute_read(
            "SELECT l.folio AS lote, mt.codigo AS material, l.lote_proveedor, pr.nombre AS proveedor, -SUM(m.cantidad) AS usado "
            "FROM movimientos m JOIN lotes_material l ON l.id=m.lote_id JOIN materiales mt ON mt.id=m.material_id "
            "LEFT JOIN proveedores pr ON pr.id=l.proveedor_id WHERE m.op_id=%s "
            "GROUP BY l.folio, mt.codigo, l.lote_proveedor, pr.nombre", (op_id,))
        cab["inspecciones"] = execute_read(
            "SELECT fecha, tipo, resultado, inspector, notas FROM inspecciones WHERE op_id=%s ORDER BY id", (op_id,))
        cab["embarques"] = execute_read(
            "SELECT e.folio, e.fecha, l.cantidad, e.estado, e.recibio FROM embarque_lineas l JOIN embarques e ON e.id=l.embarque_id "
            "WHERE l.pedido_id=%s ORDER BY e.id", (cab.pop("pedido_id"),))
        salida.append(cab)
    return salida


EXPORTABLES = {
    "cotizaciones": comercial.cotizaciones, "pedidos": comercial.pedidos, "compras": almacen.compras,
    "lotes": almacen.lotes, "existencias": almacen.existencias, "ordenes": produccion.ordenes,
    "planeacion": produccion.planeacion, "paros": produccion.paros, "inspecciones": calidad.inspecciones,
    "no-conformidades": calidad.no_conformidades, "producto-terminado": embarques.producto_terminado,
    "embarques": embarques.listar, "mantenimientos": mantenimiento.listar,
}
ROLES_EXPORTAR = {"cotizaciones": comercial.VE_PRECIOS,
                  "pedidos": ("admin", "ventas", "visor", "planeacion", "almacen", "lider")}


def celda(v):
    """Evita que un texto capturado se ejecute como fórmula al abrir el Excel."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@"):
        return "'" + v
    return v


@router.get("/exportar/{nombre}")
def exportar(nombre: str, user=Depends(requiere(*OFICINA))):
    import openpyxl
    from openpyxl.styles import Font
    if nombre not in EXPORTABLES:
        error("Reporte inexistente", 404)
    if user["role"] not in ROLES_EXPORTAR.get(nombre, OFICINA):
        error("Tu rol no puede ver este reporte", 403)
    filas = EXPORTABLES[nombre](user)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = nombre[:30]
    if filas:
        columnas = list(filas[0])
        ws.append([c.replace("_", " ").capitalize() for c in columnas])
        for c in ws[1]:
            c.font = Font(bold=True)
        for f in filas:
            ws.append([celda(f[c]) for c in columnas])
        ws.freeze_panes = "A2"
        for i, _ in enumerate(columnas, 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 20
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="{nombre}_{hoy()}.xlsx"'})
