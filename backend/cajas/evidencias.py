"""Evidencias: secciones, video por partes, borrado y descarga en ZIP."""
import io
import uuid
import zipfile

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile

from auth import verify_token
from cajas.comun import error, insertar
from cajas.roles import requiere
from db import execute_read, transaccion

router = APIRouter(prefix="/api/cajas/evidencias", tags=["evidencias"])
SECCIONES = ("material", "ajuste", "proceso", "terminado")
ENTIDADES = ("tarea", "operacion", "orden", "nc", "producto", "embarque")
PARTE, MAX_PARTES, MAXIMO = 2 * 1024 * 1024, 20, 100   # video de hasta 40 MB


def _puede_subir(user, entidad, id_):
    if user["role"] == "visor":
        error("Tu rol es de solo lectura", 403)
    if entidad not in ENTIDADES:
        error("Destino inválido", 422)
    if user["role"] == "tecnico" and entidad in ("tarea", "operacion"):
        sql = ("SELECT asignado AS u FROM tareas WHERE id=%s" if entidad == "tarea"
               else "SELECT operador AS u FROM op_operaciones WHERE id=%s")
        fila = execute_read(sql, (id_,))
        if not fila or fila[0]["u"] not in (None, user["username"]):
            error("Está asignada a otra persona", 403)


def _contenido(fila):
    if not fila["clave"]:
        return fila["contenido"]
    return b"".join(p["datos"] for p in execute_read(
        "SELECT datos FROM evidencia_partes WHERE clave=%s ORDER BY n", (fila["clave"],)))


SQL = ("SELECT a.id, a.nombre, a.mime, a.usuario, a.creado_en, m.seccion, m.clave{extra} FROM adjuntos a "
       "LEFT JOIN evidencia_meta m ON m.adjunto_id=a.id WHERE ")


@router.get("/{entidad}/{id_}")
def listar(entidad: str, id_: int, user=Depends(verify_token)):
    return execute_read(SQL.format(extra="") + "a.entidad=%s AND a.entidad_id=%s ORDER BY a.id", (entidad, id_))


@router.get("/archivo/{adjunto}")
def archivo(adjunto: int, user=Depends(verify_token)):
    f = execute_read(SQL.format(extra=", a.contenido") + "a.id=%s", (adjunto,))
    if not f:
        error("Evidencia no encontrada", 404)
    return Response(_contenido(f[0]), media_type=f[0]["mime"], headers={"X-Content-Type-Options": "nosniff"})


@router.post("/seccion/{adjunto}")
def seccion(adjunto: int, seccion: str = Form(...), user=Depends(verify_token)):
    f = execute_read("SELECT entidad, entidad_id, usuario FROM adjuntos WHERE id=%s", (adjunto,))
    if not f or f[0]["usuario"] != user["username"] or seccion not in SECCIONES:
        error("No se puede clasificar esta evidencia", 422)
    with transaccion() as cur:
        cur.execute("REPLACE INTO evidencia_meta (adjunto_id, seccion) VALUES (%s,%s)", (adjunto, seccion))
    return {"ok": True}


@router.post("/video/parte")
def parte(clave: str = Form(...), n: int = Form(...), archivo: UploadFile = File(...), user=Depends(verify_token)):
    datos = archivo.file.read(PARTE + 1)
    if user["role"] == "visor" or len(datos) > PARTE or not 0 <= n < MAX_PARTES or len(clave) != 36:
        error("Parte inválida", 422)
    with transaccion() as cur:
        cur.execute("REPLACE INTO evidencia_partes (clave, n, usuario, datos) VALUES (%s,%s,%s,%s)",
                    (clave, n, user["username"], datos))
    return {"ok": True}


@router.post("/video/terminar")
def terminar_video(clave: str = Form(...), partes: int = Form(...), entidad: str = Form(...),
                   entidad_id: int = Form(...), seccion: str = Form("proceso"), user=Depends(verify_token)):
    _puede_subir(user, entidad, entidad_id)
    filas = execute_read("SELECT n FROM evidencia_partes WHERE clave=%s AND usuario=%s", (clave, user["username"]))
    if sorted(f["n"] for f in filas) != list(range(partes)) or seccion not in SECCIONES:
        error("El video llegó incompleto, vuelve a subirlo", 422)
    ini = execute_read("SELECT datos FROM evidencia_partes WHERE clave=%s AND n=0", (clave,))[0]["datos"]
    mime = "video/mp4" if ini[4:8] == b"ftyp" else "video/webm" if ini[:4] == b"\x1aE\xdf\xa3" else None
    if not mime:
        error("Solo videos MP4, MOV o WebM", 422)
    if execute_read("SELECT COUNT(*) AS n FROM adjuntos WHERE entidad=%s AND entidad_id=%s",
                    (entidad, entidad_id))[0]["n"] >= MAXIMO:
        error("Máximo 100 evidencias")
    with transaccion() as cur:
        id_ = insertar(cur, "adjuntos", {"entidad": entidad, "entidad_id": entidad_id, "nombre": "video",
                                         "mime": mime, "contenido": b"", "usuario": user["username"]})
        cur.execute("INSERT INTO evidencia_meta (adjunto_id, seccion, clave) VALUES (%s,%s,%s)", (id_, seccion, clave))
    return {"id": id_}


@router.delete("/archivo/{adjunto}")
def borrar(adjunto: int, user=Depends(requiere("admin", "lider", "calidad"))):
    with transaccion() as cur:
        cur.execute("DELETE p FROM evidencia_partes p JOIN evidencia_meta m ON m.clave=p.clave WHERE m.adjunto_id=%s", (adjunto,))
        cur.execute("DELETE FROM evidencia_meta WHERE adjunto_id=%s", (adjunto,))
        cur.execute("DELETE FROM adjuntos WHERE id=%s", (adjunto,))
    return {"ok": True}


@router.get("/zip/{entidad}/{id_}")
def descargar_zip(entidad: str, id_: int, user=Depends(requiere("admin", "lider", "calidad", "planeacion"))):
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_STORED) as z:
        for f in execute_read(SQL.format(extra=", a.contenido") + "a.entidad=%s AND a.entidad_id=%s", (entidad, id_)):
            z.writestr(f"{f['seccion'] or 'sin_seccion'}/{f['id']}.{f['mime'].split('/')[1]}", _contenido(f))
    return Response(salida.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{uuid.uuid4().hex[:8]}.zip"'})
