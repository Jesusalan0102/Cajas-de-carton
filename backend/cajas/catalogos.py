"""
Catálogos (clientes, proveedores, materiales, máquinas, herramentales, productos, planes preventivos).
La definición de campos vive aquí y las pantallas se construyen a partir de ella.
"""
from datetime import date

import pymysql
from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel, Field

from auth import verify_token
from cajas import calculo
from cajas.comun import actualizar, error, insertar, uno
from cajas.roles import OFICINA, requiere
from db import execute_read, execute_write, transaccion

router = APIRouter(prefix="/api/cajas", tags=["catalogos"])


def c(nombre, etiqueta, tipo="texto", **extra):
    return {"nombre": nombre, "etiqueta": etiqueta, "tipo": tipo, **extra}


def lista(valores: dict):
    return [[k, v] for k, v in valores.items()]


TIPOS_MATERIAL = {"lamina": "Lámina corrugada", "papel": "Papel en rollo", "tinta": "Tinta", "adhesivo": "Adhesivo",
                  "grapa": "Grapa", "fleje": "Fleje / película", "otro": "Otro"}
UNIDADES = {"m2": "m²", "kg": "kg", "hoja": "hoja", "pza": "pieza", "lt": "litro"}

CATALOGOS = {
    "clientes": {"titulo": "Clientes", "editan": ("admin", "ventas"), "orden": "nombre", "campos": [
        c("nombre", "Nombre o razón social", req=True), c("rfc", "RFC"), c("contacto", "Contacto"),
        c("telefono", "Teléfono"), c("email", "Correo"), c("direccion", "Dirección de entrega"),
        c("credito_dias", "Días de crédito", "entero"), c("activo", "Activo", "bool", defecto=1)]},
    "proveedores": {"titulo": "Proveedores", "editan": ("admin", "almacen"), "orden": "nombre", "campos": [
        c("nombre", "Nombre", req=True), c("contacto", "Contacto"), c("telefono", "Teléfono"), c("email", "Correo"),
        c("dias_entrega", "Días de entrega", "entero"), c("activo", "Activo", "bool", defecto=1)]},
    "materiales": {"titulo": "Materiales", "editan": ("admin", "almacen", "diseno"), "orden": "codigo", "campos": [
        c("codigo", "Código", req=True), c("descripcion", "Descripción", req=True),
        c("tipo", "Tipo", "opciones", opciones=lista(TIPOS_MATERIAL), req=True),
        c("unidad", "Unidad", "opciones", opciones=lista(UNIDADES), req=True),
        c("flauta", "Flauta", "opciones", opciones=[[f, f] for f in calculo.CALIBRES]),
        c("ect", "ECT (kN/m)", "numero"), c("gramaje", "Gramaje (g/m²)", "numero"),
        c("costo_unitario", "Costo por unidad", "numero"), c("stock_minimo", "Existencia mínima", "numero"),
        c("activo", "Activo", "bool", defecto=1)]},
    "maquinas": {"titulo": "Máquinas", "editan": ("admin", "planeacion", "lider"), "orden": "codigo", "campos": [
        c("codigo", "Código", req=True), c("nombre", "Nombre", req=True),
        c("proceso", "Proceso", "opciones", req=True,
          opciones=lista({k: v for k, v in calculo.PROCESOS.items() if k != "retrabajo"})),
        c("velocidad_hora", "Velocidad (piezas/hora)", "entero"), c("preparacion_min", "Preparación (min)", "entero"),
        c("activo", "Activo", "bool", defecto=1)]},
    "herramentales": {"titulo": "Troqueles y grabados", "editan": ("admin", "diseno"), "orden": "codigo", "campos": [
        c("codigo", "Código", req=True),
        c("tipo", "Tipo", "opciones", req=True, opciones=lista({"troquel": "Troquel / suaje", "grabado": "Grabado / cliché"})),
        c("cliente_id", "Cliente", "ref", ref="clientes"), c("descripcion", "Descripción"), c("ubicacion", "Ubicación en rack"),
        c("golpes", "Golpes acumulados", "entero", defecto=0), c("vida_util", "Vida útil (golpes)", "entero"),
        c("activo", "Activo", "bool", defecto=1)]},
    "productos": {"titulo": "Fichas técnicas", "editan": ("admin", "diseno"), "orden": "codigo", "campos": [
        c("codigo", "Código", req=True), c("cliente_id", "Cliente", "ref", ref="clientes", req=True),
        c("nombre", "Nombre de la caja", req=True),
        c("estilo", "Estilo FEFCO", "opciones", opciones=lista(calculo.ESTILOS), req=True, defecto="0201"),
        c("largo_mm", "Largo interno (mm)", "numero", req=True), c("ancho_mm", "Ancho interno (mm)", "numero", req=True),
        c("alto_mm", "Alto interno (mm)", "numero", req=True),
        c("flauta", "Flauta", "opciones", opciones=[[f, f] for f in calculo.CALIBRES], req=True, defecto="C"),
        c("material_id", "Material principal", "ref", ref="materiales"),
        c("lamina_largo_mm", "Lámina: largo (mm)", "numero", ayuda="Vacío = se calcula (cajas ranuradas)"),
        c("lamina_ancho_mm", "Lámina: ancho (mm)", "numero", ayuda="Vacío = se calcula (cajas ranuradas)"),
        c("piezas_por_hoja", "Cajas por hoja", "entero", defecto=1), c("tintas", "Número de tintas", "entero", defecto=0),
        c("union_tipo", "Unión", "opciones", defecto="pegado",
          opciones=lista({"pegado": "Pegado", "grapado": "Grapado", "ninguno": "Sin unión"})),
        c("piezas_atado", "Cajas por atado", "entero", defecto=25),
        c("troquel_id", "Troquel", "ref", ref="herramentales"), c("grabado_id", "Grabado", "ref", ref="herramentales"),
        c("revision", "Revisión", defecto="A"), c("aprobado", "Muestra aprobada por el cliente", "bool", defecto=0),
        c("notas", "Notas", "largo"), c("activo", "Activo", "bool", defecto=1)]},
    "planes": {"titulo": "Mantenimiento preventivo", "tabla": "planes_preventivos", "editan": ("admin", "lider", "planeacion"),
               "orden": "proxima", "campos": [
        c("maquina_id", "Máquina", "ref", ref="maquinas", req=True), c("actividad", "Actividad", req=True),
        c("cada_dias", "Cada cuántos días", "entero", req=True), c("proxima", "Próxima fecha", "fecha", req=True),
        c("activo", "Activo", "bool", defecto=1)]},
}

ETIQUETA_REF = {"clientes": "nombre", "proveedores": "nombre", "materiales": "CONCAT(codigo,' · ',descripcion)",
                "maquinas": "CONCAT(codigo,' · ',nombre)", "herramentales": "codigo",
                "productos": "CONCAT(codigo,' · ',nombre)"}


def limpiar(campos: list, datos: dict, parcial: bool) -> dict:
    """Valida y convierte lo que llega del formulario. Ignora cualquier campo que no esté definido."""
    salida = {}
    for f in campos:
        n = f["nombre"]
        if parcial and n not in datos:
            continue
        v = datos.get(n, f.get("defecto"))
        if isinstance(v, str):
            v = v.strip()
        if v in ("", None):
            if f.get("req"):
                error(f"Falta «{f['etiqueta']}»", 422)
            salida[n] = f.get("defecto")
            continue
        try:
            if f["tipo"] in ("entero", "ref"):
                v = int(v)
            elif f["tipo"] == "numero":
                v = float(v)
            elif f["tipo"] == "bool":
                v = 1 if v in (True, 1, "1", "true") else 0
            elif f["tipo"] == "fecha":
                v = date.fromisoformat(str(v))
            else:
                v = str(v)
        except (TypeError, ValueError):
            error(f"Valor inválido en «{f['etiqueta']}»", 422)
        if f["tipo"] in ("entero", "numero") and not (0 <= v < 1e12):
            error(f"«{f['etiqueta']}» debe ser un número positivo", 422)
        if f["tipo"] == "opciones" and v not in [o[0] for o in f["opciones"]]:
            error(f"Opción inválida en «{f['etiqueta']}»", 422)
        salida[n] = v
    return salida


def _definicion(nombre: str) -> dict:
    d = CATALOGOS.get(nombre)
    if not d:
        error("Catálogo inexistente", 404)
    return {**d, "tabla": d.get("tabla", nombre)}


@router.get("/meta")
def meta(user=Depends(verify_token)):
    return {
        "catalogos": {k: {"titulo": v["titulo"], "campos": v["campos"], "puede_editar": user["role"] in v["editan"]}
                      for k, v in CATALOGOS.items()},
        "procesos": calculo.PROCESOS, "estilos": calculo.ESTILOS,
    }


@router.get("/opciones/{nombre}")
def opciones(nombre: str, user=Depends(requiere(*OFICINA))):
    if nombre not in ETIQUETA_REF:
        error("Catálogo inexistente", 404)
    return execute_read(f"SELECT id, {ETIQUETA_REF[nombre]} AS texto FROM {nombre} ORDER BY texto LIMIT 2000")


@router.get("/catalogo/{nombre}")
def listar(nombre: str, user=Depends(requiere(*OFICINA))):
    d = _definicion(nombre)
    return execute_read(f"SELECT * FROM {d['tabla']} ORDER BY {d['orden']} LIMIT 2000")


def _completar_producto(cur, datos: dict, id_: int = None):
    """Calcula la lámina de las cajas ranuradas y exige su medida en las demás."""
    actual = uno(cur, "SELECT * FROM productos WHERE id=%s", (id_,), "Producto") if id_ else {}
    p = {**actual, **datos}
    for medida in ("largo_mm", "ancho_mm", "alto_mm"):
        if not p.get(medida) or float(p[medida]) <= 0:
            error("Las medidas de la caja deben ser mayores que cero", 422)
    cambio = not id_ or any(k in datos and str(datos[k]) != str(actual.get(k)) for k in
                            ("estilo", "largo_mm", "ancho_mm", "alto_mm", "flauta"))
    calc = calculo.lamina_desplegada(p["estilo"], float(p["largo_mm"]), float(p["ancho_mm"]), float(p["alto_mm"]), p["flauta"])
    if calc:
        # Se recalcula si cambiaron las medidas y nadie escribió una lámina distinta a la anterior.
        for k, v in zip(("lamina_largo_mm", "lamina_ancho_mm"), calc):
            capturado = datos.get(k)
            igual_que_antes = id_ and capturado is not None and actual.get(k) is not None and float(capturado) == float(actual[k])
            if not p.get(k) or (cambio and (capturado is None or igual_que_antes)):
                datos[k] = v
    elif not p.get("lamina_largo_mm") or not p.get("lamina_ancho_mm"):
        error("Este estilo necesita que captures el largo y ancho de la lámina (tomados del suaje)", 422)


def _guardar(nombre: str, datos: dict, user: dict, id_: int = None):
    d = _definicion(nombre)
    if user["role"] not in d["editan"]:
        error("Tu rol no puede modificar este catálogo", 403)
    limpio = limpiar(d["campos"], datos, parcial=bool(id_))
    if not limpio:
        error("No hay nada que guardar", 422)
    try:
        with transaccion() as cur:
            if nombre == "productos":
                _completar_producto(cur, limpio, id_)
            if id_:
                uno(cur, f"SELECT id FROM {d['tabla']} WHERE id=%s", (id_,), bloquear=True)
                actualizar(cur, d["tabla"], limpio, id_)
                return {"id": id_}
            # Los campos vacíos se omiten para que la base aplique su valor por defecto.
            return {"id": insertar(cur, d["tabla"], {k: v for k, v in limpio.items() if v is not None})}
    except pymysql.err.IntegrityError as e:
        error("Ya existe un registro con ese código" if e.args[0] == 1062 else "Falta un dato obligatorio", 409)
    except pymysql.err.DataError:
        error("Algún texto o número es demasiado grande", 422)


@router.post("/catalogo/{nombre}")
def crear(nombre: str, datos: dict = Body(...), user=Depends(verify_token)):
    return _guardar(nombre, datos, user)


@router.put("/catalogo/{nombre}/{id_}")
def editar(nombre: str, id_: int, datos: dict = Body(...), user=Depends(verify_token)):
    return _guardar(nombre, datos, user, id_)


# ── materiales adicionales por caja ──
class LineaBom(BaseModel):
    material_id: int
    consumo_por_caja: float = Field(gt=0, lt=1e6)


@router.get("/productos/{id_}/materiales")
def bom(id_: int, user=Depends(requiere(*OFICINA))):
    return execute_read(
        "SELECT pm.material_id, CONCAT(m.codigo,' · ',m.descripcion) AS material, pm.consumo_por_caja, m.unidad "
        "FROM producto_materiales pm JOIN materiales m ON m.id=pm.material_id WHERE pm.producto_id=%s", (id_,))


@router.post("/productos/{id_}/materiales")
def agregar_bom(id_: int, data: LineaBom, user=Depends(requiere("admin", "diseno"))):
    with transaccion() as cur:
        uno(cur, "SELECT id FROM productos WHERE id=%s", (id_,), "Producto")
        uno(cur, "SELECT id FROM materiales WHERE id=%s", (data.material_id,), "Material")
        cur.execute("INSERT INTO producto_materiales (producto_id, material_id, consumo_por_caja) VALUES (%s,%s,%s) "
                    "ON DUPLICATE KEY UPDATE consumo_por_caja=VALUES(consumo_por_caja)",
                    (id_, data.material_id, data.consumo_por_caja))
    return {"ok": True}


@router.delete("/productos/{id_}/materiales/{material_id}")
def quitar_bom(id_: int, material_id: int, user=Depends(requiere("admin", "diseno"))):
    execute_write("DELETE FROM producto_materiales WHERE producto_id=%s AND material_id=%s", (id_, material_id))
    return {"ok": True}
