#!/usr/bin/env python3
"""
Carga datos de ejemplo en una instalación NUEVA de pruebas (no la uses en la base de producción).

    python herramientas/datos_demo.py http://localhost:8000 usuario_admin contraseña
"""
import sys
from datetime import date, timedelta

import requests


def main(base, usuario, clave):
    s = requests.Session()
    r = s.post(f"{base}/api/auth/login", json={"username": usuario, "password": clave}, timeout=30)
    r.raise_for_status()
    s.headers["Authorization"] = "Bearer " + r.json()["access_token"]

    def api(ruta, datos=None, metodo="POST"):
        ruta = ruta if ruta.startswith("/") else "/api/cajas/" + ruta
        r = s.request(metodo, base + ruta, json=datos, timeout=30)
        if not r.ok:
            sys.exit(f"{ruta}: {r.status_code} {r.text}")
        return r.json()

    if api("catalogo/clientes", metodo="GET"):
        sys.exit("La base ya tiene clientes: los datos de ejemplo solo se cargan en una instalación vacía.")

    def alta(catalogo, **datos):
        return api(f"catalogo/{catalogo}", datos)["id"]

    cli = alta("clientes", nombre="Frutas del Valle (ejemplo)", contacto="Laura", direccion="Parque industrial, Tecate")
    prov = alta("proveedores", nombre="Papelera (ejemplo)", dias_entrega=5)
    lam = alta("materiales", codigo="LAM-C32", descripcion="Lámina flauta C kraft", tipo="lamina", unidad="m2",
               flauta="C", ect=5.6, gramaje=560, costo_unitario=11.5, stock_minimo=500)
    alta("materiales", codigo="ADH-PVA", descripcion="Adhesivo PVA", tipo="adhesivo", unidad="kg",
         costo_unitario=38, stock_minimo=50)
    gra = alta("herramentales", codigo="GR-001", tipo="grabado", cliente_id=cli, vida_util=100000)
    for codigo, nombre, proceso, vel in (("IMP-1", "Flexográfica 2 colores", "impresion", 3000),
                                         ("RAN-1", "Ranuradora", "ranurado", 2500),
                                         ("SUA-1", "Suajadora plana", "suaje", 1500),
                                         ("PEG-1", "Pegadora", "pegado", 4000),
                                         ("AMA-1", "Flejadora", "amarrado", 5000)):
        alta("maquinas", codigo=codigo, nombre=nombre, proceso=proceso, velocidad_hora=vel)
    prod = alta("productos", codigo="CJ-100", cliente_id=cli, nombre="Caja tomate 10 kg", estilo="0201",
                largo_mm=400, ancho_mm=300, alto_mm=250, flauta="C", material_id=lam, tintas=2,
                grabado_id=gra, aprobado=True)

    q = api("cotizaciones", {"producto_id": prod, "cantidad": 5000})
    for estado in ("enviada", "aceptada"):
        api(f"cotizaciones/{q['id']}/estado", {"estado": estado}, "PUT")
    ped = api("pedidos", {"cotizacion_id": q["id"], "fecha_compromiso": str(date.today() + timedelta(days=7))})
    api("ordenes", {"pedido_id": ped["id"], "prioridad": 2})
    oc = api("compras", {"proveedor_id": prov, "material_id": lam, "cantidad": 6000, "costo_unitario": 11.5})
    api(f"compras/{oc['id']}/recibir", {"cantidad": 6000, "lote_proveedor": "DEMO-1"})
    print("Datos de ejemplo cargados. Siguiente paso en la app: Calidad → liberar el lote; Órdenes → surtir material.")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3])
