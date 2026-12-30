"""Bitácora, documentos imprimibles, aprobación de muestras, avisos y etiquetas QR."""
import base64
import secrets
from datetime import timedelta
from html import escape

from fastapi import APIRouter, Depends, Form, Request, Response
from fastapi.responses import HTMLResponse

from auth import verify_token
from cajas.comun import ahora, error, insertar, uno
from cajas.roles import requiere
from db import execute_read, execute_write_with_id, transaccion

router = APIRouter(tags=["extras"])
JEFES = ("admin", "lider", "calidad", "planeacion", "ventas")


async def middleware_bitacora(request: Request, call_next):
    r = await call_next(request)
    ruta = request.url.path
    if request.method != "GET" and ruta.startswith(("/api/cajas", "/muestra/")) and "/video/parte" not in ruta and r.status_code < 400:
        try:
            usuario = verify_token(request.headers.get("authorization", "")[7:])["username"]
        except Exception:
            usuario = "cliente" if ruta.startswith("/muestra/") else "?"
        try:
            execute_write_with_id("INSERT INTO bitacora (usuario, metodo, ruta) VALUES (%s,%s,%s)",
                                  (usuario, request.method, ruta[:200]))
        except Exception:
            pass
    return r


@router.get("/api/cajas/bitacora")
def bitacora(user=Depends(requiere("admin"))):
    return execute_read("SELECT usuario, metodo, ruta, creado_en FROM bitacora ORDER BY id DESC LIMIT 300")


DOCS = {
    "cotizacion": ("Cotización", "SELECT c.folio, cl.nombre AS cliente, p.nombre AS producto, c.cantidad, c.precio_unitario, c.precio_total, c.vigencia "
                   "FROM cotizaciones c JOIN clientes cl ON cl.id=c.cliente_id JOIN productos p ON p.id=c.producto_id WHERE c.id=%s"),
    "orden": ("Orden de producción", "SELECT o.folio, p.codigo, p.nombre AS producto, o.cantidad, o.estado, p.largo_mm, p.ancho_mm, p.alto_mm, p.flauta "
              "FROM ordenes_produccion o JOIN productos p ON p.id=o.producto_id WHERE o.id=%s"),
    "remision": ("Remisión", "SELECT em.folio, cl.nombre AS cliente, em.fecha, pe.folio AS pedido, p.nombre AS producto, l.cantidad "
                 "FROM embarques em JOIN clientes cl ON cl.id=em.cliente_id JOIN embarque_lineas l ON l.embarque_id=em.id "
                 "JOIN pedidos pe ON pe.id=l.pedido_id JOIN productos p ON p.id=pe.producto_id WHERE em.id=%s"),
    "certificado": ("Certificado de calidad", "SELECT fecha, gramaje, humedad, ect, bct_kgf, resultado, inspector FROM inspecciones WHERE op_id=%s"),
}


@router.get("/api/cajas/documento/{tipo}/{id_}")
def documento(tipo: str, id_: int, user=Depends(requiere(*JEFES))):
    if tipo not in DOCS:
        error("Documento desconocido", 404)
    titulo, sql = DOCS[tipo]
    filas = execute_read(sql, (id_,))
    if not filas:
        error("No hay datos para ese documento", 404)
    tablas = "".join("<table>" + "".join(f"<tr><th>{escape(k.replace('_', ' '))}<td>{escape(str(v if v is not None else '—'))}"
                                         for k, v in f.items()) + "</table>" for f in filas)
    return HTMLResponse(f"<!doctype html><meta charset=utf-8><title>{titulo}</title><style>body{{font:14px sans-serif;margin:32px}}"
                        "table{width:100%;border-collapse:collapse;margin-bottom:16px}th,td{border:1px solid #999;padding:6px;text-align:left}"
                        f"th{{width:35%}}</style><h1>{titulo}</h1>{tablas}")


@router.post("/api/cajas/muestras/{producto}/enlace")
def enlace(producto: int, user=Depends(requiere(*JEFES))):
    with transaccion() as cur:
        p = uno(cur, "SELECT revision FROM productos WHERE id=%s", (producto,), "Producto")
        token = secrets.token_urlsafe(32)
        cur.execute("DELETE FROM aprobaciones WHERE producto_id=%s AND estado='pendiente'", (producto,))
        insertar(cur, "aprobaciones", {"token": token, "producto_id": producto, "revision": p["revision"],
                                       "vence": ahora() + timedelta(days=15)})
    return {"url": f"/muestra/{token}"}


SQL_MUESTRA = ("SELECT a.id, a.estado, a.producto_id, a.revision, p.revision AS actual, p.nombre, p.largo_mm, p.ancho_mm, p.alto_mm, p.flauta "
               "FROM aprobaciones a JOIN productos p ON p.id=a.producto_id WHERE a.token=%s AND a.vence > %s")


def _pagina(cuerpo):
    return HTMLResponse("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
                        "<meta name=robots content=noindex><body style='font:16px sans-serif;max-width:640px;margin:auto;padding:20px'>" + cuerpo)


@router.get("/muestra/{token}")
def ver_muestra(token: str):
    f = execute_read(SQL_MUESTRA, (token, ahora()))
    if not f or f[0]["estado"] != "pendiente" or f[0]["revision"] != f[0]["actual"]:
        return _pagina("<p>Este enlace ya se usó, venció o la muestra cambió.</p>")
    m = f[0]
    fotos = execute_read("SELECT mime, contenido FROM adjuntos WHERE entidad='producto' AND entidad_id=%s AND mime LIKE 'image/%%' LIMIT 6",
                         (m["producto_id"],))
    imgs = "".join(f"<img style='max-width:100%' src='data:{x['mime']};base64,{base64.b64encode(x['contenido']).decode()}'>" for x in fotos)
    return _pagina(f"<h1>{escape(m['nombre'])}</h1><p>{m['largo_mm']} × {m['ancho_mm']} × {m['alto_mm']} mm · flauta {escape(str(m['flauta']))} · revisión {escape(str(m['revision']))}</p>{imgs}"
                   "<form method=post><p><input name=nombre required maxlength=80 placeholder='Tu nombre'><p><textarea name=comentario maxlength=500 placeholder='Comentario'></textarea>"
                   "<p><button name=decision value=aprobada>Aprobar muestra</button> <button name=decision value=rechazada>Rechazar</button></form>")


@router.post("/muestra/{token}")
def responder(token: str, decision: str = Form(...), nombre: str = Form(...), comentario: str = Form("")):
    if decision not in ("aprobada", "rechazada"):
        error("Respuesta inválida", 422)
    with transaccion() as cur:
        m = uno(cur, SQL_MUESTRA, (token, ahora()), "Enlace", bloquear=True)
        if m["estado"] != "pendiente" or m["revision"] != m["actual"]:
            error("El enlace ya no es válido")
        cur.execute("UPDATE aprobaciones SET estado=%s, nombre=%s, comentario=%s, respondido_en=%s WHERE id=%s",
                    (decision, nombre[:80], comentario[:500], ahora(), m["id"]))
        if decision == "aprobada":
            cur.execute("UPDATE productos SET aprobado=1 WHERE id=%s", (m["producto_id"],))
    return _pagina("<h1>Gracias, tu respuesta quedó registrada.</h1>")


@router.get("/api/cajas/avisos")
def avisos(user=Depends(verify_token)):
    lista = [f"{'Evidencia rechazada' if t['estado'] == 'rechazada' else 'Tarea asignada'}: {t['titulo']}" for t in execute_read(
        "SELECT titulo, estado FROM tareas WHERE asignado=%s AND estado IN ('pendiente','rechazada') LIMIT 20", (user["username"],))]
    if user["role"] in JEFES:
        lista += [f"Pedido atrasado: {p['folio']}" for p in execute_read(
            "SELECT folio FROM pedidos WHERE fecha_compromiso < %s AND embarcado < cantidad AND estado <> 'cancelado' LIMIT 20", (ahora().date(),))]
    return lista
