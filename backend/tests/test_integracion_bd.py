"""
Flujo completo contra una base MySQL/MariaDB real y VACÍA (crea tablas y datos).

    JASS_TEST_DB=1 DB_HOST=127.0.0.1 DB_USER=… DB_PASSWORD=… DB_NAME=… python -m pytest tests/test_integracion_bd.py
"""
import os
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.skipif(os.getenv("JASS_TEST_DB") != "1", reason="requiere una base de datos (JASS_TEST_DB=1)")

CLAVE = "clave-segura-123"


@pytest.fixture(scope="module")
def app():
    os.environ["SETUP_TOKEN"] = "codigo-prueba"
    from main import app
    with TestClient(app) as cliente:
        yield cliente


def sesion(app, usuario):
    r = app.post("/api/auth/login", json={"username": usuario, "password": CLAVE})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_flujo_completo(app):
    r = app.post("/api/setup", json={"codigo": "codigo-prueba", "empresa": "Cartones Demo", "username": "jefe",
                                     "nombre_completo": "Administrador", "password": CLAVE})
    assert r.status_code == 200, r.text
    admin = sesion(app, "jefe")

    def pedir(metodo, ruta, esperado=200, quien=None, **kw):
        ruta = ruta if ruta.startswith("/") else "/api/cajas/" + ruta
        r = app.request(metodo, ruta, headers=quien or admin, **kw)
        assert r.status_code == esperado, f"{metodo} {ruta}: {r.status_code} {r.text}"
        return r.json() if "json" in r.headers.get("content-type", "") else r

    for rol, usuario in (("tecnico", "operador"), ("ventas", "vendedora")):
        pedir("POST", "/api/usuarios/", json={"username": usuario, "password": CLAVE, "role": rol})
    operador, ventas = sesion(app, "operador"), sesion(app, "vendedora")

    def alta(catalogo, **datos):
        return pedir("POST", f"catalogo/{catalogo}", json=datos)["id"]

    cliente = alta("clientes", nombre="Frutas del Valle")
    proveedor = alta("proveedores", nombre="Papelera Norte")
    lamina = alta("materiales", codigo="LAM-C", descripcion="Lámina C 32 ECT", tipo="lamina", unidad="m2",
                  flauta="C", ect=5.6, gramaje=560, costo_unitario=11.5, stock_minimo=100)
    troquel_no = alta("herramentales", codigo="GR-01", tipo="grabado", vida_util=2000)
    maquinas = {p: alta("maquinas", codigo=p[:3].upper(), nombre=p, proceso=p, velocidad_hora=3000)
                for p in ("impresion", "ranurado", "pegado", "amarrado")}
    producto = alta("productos", codigo="CJ-100", cliente_id=cliente, nombre="Caja tomate 10 kg", estilo="0201",
                    largo_mm=400, ancho_mm=300, alto_mm=250, flauta="C", material_id=lamina, tintas=1,
                    grabado_id=troquel_no)
    compromiso = (date.today() + timedelta(days=10)).isoformat()

    # sin muestra aprobada no se puede vender
    pedir("POST", "pedidos", 409, ventas, json={"producto_id": producto, "cantidad": 1000, "fecha_compromiso": compromiso})
    pedir("PUT", f"catalogo/productos/{producto}", json={"aprobado": True})

    cot = pedir("POST", "cotizaciones", quien=ventas, json={"producto_id": producto, "cantidad": 1000})
    assert cot["precio_unitario"] > 0 and cot["bct_estimado_kgf"] > 0
    pedir("PUT", f"cotizaciones/{cot['id']}/estado", quien=ventas, json={"estado": "enviada"})
    pedir("PUT", f"cotizaciones/{cot['id']}/estado", quien=ventas, json={"estado": "aceptada"})
    pedido = pedir("POST", "pedidos", quien=ventas, json={"cotizacion_id": cot["id"], "fecha_compromiso": compromiso})
    pedir("POST", "pedidos", 409, ventas, json={"cotizacion_id": cot["id"], "fecha_compromiso": compromiso})

    # permisos
    pedir("GET", "cotizaciones", 403, operador)
    pedir("POST", "catalogo/materiales", 403, operador, json={})

    orden = pedir("POST", "ordenes", json={"pedido_id": pedido["id"]})
    assert orden["ruta"] == ["impresion", "ranurado", "pegado", "amarrado"]
    pedir("POST", "ordenes", 409, json={"pedido_id": pedido["id"]})
    detalle = pedir("GET", f"ordenes/{orden['id']}")
    ops = detalle["operaciones"]
    requerido = float(detalle["materiales"][0]["requerido"])

    pedir("POST", f"operaciones/{ops[0]['id']}/iniciar", 409, operador, json={"maquina_id": maquinas["impresion"]})

    # compra -> cuarentena -> liberación -> surtido
    oc = pedir("POST", "compras", json={"proveedor_id": proveedor, "material_id": lamina, "cantidad": 2000})
    lote = pedir("POST", f"compras/{oc['id']}/recibir", json={"cantidad": 2000, "lote_proveedor": "PN-77"})
    assert pedir("POST", f"ordenes/{orden['id']}/surtir")["entregado"] == []      # sigue en cuarentena
    pedir("POST", "inspecciones", json={"tipo": "recepcion", "lote_id": lote["lote_id"], "resultado": "aprobado"})
    surtido = pedir("POST", f"ordenes/{orden['id']}/surtir")
    assert surtido["faltantes"] == [] and surtido["entregado"][0]["cantidad"] == pytest.approx(requerido)

    # piso
    pedir("POST", f"operaciones/{ops[1]['id']}/iniciar", 409, operador, json={"maquina_id": maquinas["ranurado"]})
    piezas = 1040
    for i, o in enumerate(ops):
        pedir("POST", f"operaciones/{o['id']}/iniciar", quien=operador, json={"maquina_id": maquinas[o["proceso"]]})
        if i == 0:
            pedir("POST", f"operaciones/{o['id']}/pausar", quien=operador, json={"motivo": "falla"})
            pedir("POST", f"operaciones/{o['id']}/iniciar", quien=operador, json={})
        pedir("POST", f"operaciones/{o['id']}/terminar", 409 if i else 422, operador,
              json={"buenas": 999999, "merma": 0})
        pedir("POST", f"operaciones/{o['id']}/terminar", quien=operador, json={"buenas": piezas - 10, "merma": 10})
        piezas -= 10

    # sin inspección final no hay producto terminado
    assert pedir("GET", "producto-terminado") == []
    r = pedir("POST", "inspecciones", json={"tipo": "final", "op_id": orden["id"], "resultado": "rechazado",
                                            "notas": "Pegado abierto"})
    nc = pedir("GET", "no-conformidades")[0]
    assert r["no_conformidad"] == nc["folio"]
    pedir("POST", f"no-conformidades/{nc['id']}/disposicion", json={"disposicion": "retrabajo"})
    retrabajo = pedir("GET", f"ordenes/{orden['id']}")["operaciones"][-1]
    pedir("POST", f"operaciones/{retrabajo['id']}/iniciar", quien=operador, json={"maquina_id": maquinas["pegado"]})
    pedir("POST", f"operaciones/{retrabajo['id']}/terminar", quien=operador, json={"buenas": 1000, "merma": 0})
    pedir("POST", "inspecciones", json={"tipo": "final", "op_id": orden["id"], "resultado": "aprobado"})
    assert int(pedir("GET", "producto-terminado")[0]["existencia"]) == 1000

    # embarques: no más de lo que hay; cancelar regresa las piezas
    def embarcar(n, esperado=200):
        return pedir("POST", "embarques", esperado, json={"fecha": date.today().isoformat(),
                                                          "lineas": [{"pedido_id": pedido["id"], "cantidad": n}]})
    embarcar(1001, 409)
    primero = embarcar(400)
    pedir("PUT", f"embarques/{primero['id']}/estado", json={"estado": "cancelado"})
    assert int(pedir("GET", "producto-terminado")[0]["existencia"]) == 1000
    envio = embarcar(1000)
    pedir("PUT", f"embarques/{envio['id']}/estado", json={"estado": "en_ruta"})
    pedir("PUT", f"embarques/{envio['id']}/estado", json={"estado": "entregado", "recibio": "Juan"})
    assert pedir("GET", "pedidos")[0]["estado"] == "embarcado"

    # trazabilidad desde el lote de materia prima
    t = pedir("GET", f"trazabilidad?folio={lote['folio']}")
    assert t[0]["folio"] == orden["folio"] and t[0]["lotes"][0]["lote_proveedor"] == "PN-77"

    # mantenimiento, tablero y exportaciones
    plan = alta("planes", maquina_id=maquinas["pegado"], actividad="Limpiar aplicador", cada_dias=7,
                proxima=date.today().isoformat())
    pedir("POST", "mantenimientos", json={"maquina_id": maquinas["pegado"], "descripcion": "Limpiar aplicador",
                                          "tipo": "preventivo", "plan_id": plan})
    mt = pedir("GET", "mantenimientos")[0]
    pedir("POST", f"mantenimientos/{mt['id']}/cerrar", json={"solucion": "Hecho"})
    tablero = pedir("GET", "tablero")
    assert tablero["entregas_a_tiempo_pct"] == 100 and tablero["merma_pct"] > 0 and len(tablero["maquinas"]) == 4
    from cajas.reportes import EXPORTABLES
    for nombre in EXPORTABLES:
        assert pedir("GET", f"exportar/{nombre}").content[:2] == b"PK", nombre

    # asistencia: ya no responde sin sesión
    for ruta in ("/api/asistencia/registros", "/api/asistencia/configuracion"):
        assert app.get(ruta).status_code == 401
    assert app.post("/api/asistencia/configuracion", json={"lat_fija": 1, "lon_fija": 1, "radio_metros": 1}).status_code == 401
    pedir("GET", "/api/asistencia/registros", 403, operador)
    pedir("GET", "/api/asistencia/configuracion", quien=operador)
    pedir("GET", "/api/horarios/resumen?semana=" + date.today().isoformat())
