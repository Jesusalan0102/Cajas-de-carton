"""Tablas del sistema. Cada sentencia va por separado (TiDB rechaza cambios combinados) y es idempotente."""
import logging

logger = logging.getLogger(__name__)

ID = "id INT AUTO_INCREMENT PRIMARY KEY"
CREADO = "creado_en DATETIME DEFAULT CURRENT_TIMESTAMP"

TABLAS = {
    "users": f"{ID}, username VARCHAR(80) NOT NULL UNIQUE, password VARCHAR(255) NOT NULL, "
             "role VARCHAR(20) NOT NULL DEFAULT 'tecnico', nombre_completo VARCHAR(120), puesto VARCHAR(100), "
             "foto_url MEDIUMTEXT",
    "folios": "serie VARCHAR(20) PRIMARY KEY, ultimo INT NOT NULL",

    # ── asistencia ──
    "horarios": f"{ID}, username VARCHAR(80) NOT NULL, fecha DATE NOT NULL, semana VARCHAR(20), "
                "hora_entrada TIME, hora_salida TIME, UNIQUE KEY u_dia (username, fecha)",
    "registros_asistencia": f"{ID}, username VARCHAR(80) NOT NULL, fecha DATE NOT NULL, tipo VARCHAR(10) NOT NULL, "
                            "hora_checkin TIME NOT NULL, latitud DOUBLE, longitud DOUBLE, distancia_metros INT, "
                            "aprobado TINYINT(1) DEFAULT 1, retardo_min INT NOT NULL DEFAULT 0, foto LONGBLOB, "
                            f"{CREADO}, INDEX i_fecha (fecha)",
    "configuracion_geocerca": f"{ID}, lat_fija DOUBLE NOT NULL, lon_fija DOUBLE NOT NULL, radio_metros INT NOT NULL",
    "comentarios_asistencia": f"{ID}, username VARCHAR(80) NOT NULL, semana DATE NOT NULL, comentario TEXT, "
                              "UNIQUE KEY u_sem (username, semana)",

    # ── catálogos ──
    "clientes": f"{ID}, nombre VARCHAR(150) NOT NULL, rfc VARCHAR(20), contacto VARCHAR(120), telefono VARCHAR(40), "
                f"email VARCHAR(120), direccion VARCHAR(255), credito_dias INT DEFAULT 0, activo TINYINT(1) DEFAULT 1, {CREADO}",
    "proveedores": f"{ID}, nombre VARCHAR(150) NOT NULL, contacto VARCHAR(120), telefono VARCHAR(40), "
                   f"email VARCHAR(120), dias_entrega INT DEFAULT 0, activo TINYINT(1) DEFAULT 1, {CREADO}",
    "materiales": f"{ID}, codigo VARCHAR(40) NOT NULL UNIQUE, descripcion VARCHAR(200) NOT NULL, tipo VARCHAR(20) NOT NULL, "
                  "unidad VARCHAR(10) NOT NULL, flauta VARCHAR(5), ect DECIMAL(6,2), gramaje DECIMAL(8,2), "
                  "costo_unitario DECIMAL(12,4) DEFAULT 0, stock_minimo DECIMAL(14,3) DEFAULT 0, activo TINYINT(1) DEFAULT 1",
    "maquinas": f"{ID}, codigo VARCHAR(30) NOT NULL UNIQUE, nombre VARCHAR(120) NOT NULL, proceso VARCHAR(20) NOT NULL, "
                "velocidad_hora INT DEFAULT 0, preparacion_min INT DEFAULT 0, activo TINYINT(1) DEFAULT 1",
    "herramentales": f"{ID}, codigo VARCHAR(40) NOT NULL UNIQUE, tipo VARCHAR(20) NOT NULL, cliente_id INT, "
                     "descripcion VARCHAR(200), ubicacion VARCHAR(60), golpes INT NOT NULL DEFAULT 0, "
                     "vida_util INT DEFAULT 0, activo TINYINT(1) DEFAULT 1",
    "productos": f"{ID}, codigo VARCHAR(40) NOT NULL UNIQUE, cliente_id INT NOT NULL, nombre VARCHAR(150) NOT NULL, "
                 "estilo VARCHAR(10) NOT NULL DEFAULT '0201', largo_mm DECIMAL(8,1) NOT NULL, ancho_mm DECIMAL(8,1) NOT NULL, "
                 "alto_mm DECIMAL(8,1) NOT NULL, flauta VARCHAR(5) NOT NULL DEFAULT 'C', material_id INT, "
                 "lamina_largo_mm DECIMAL(8,1), lamina_ancho_mm DECIMAL(8,1), piezas_por_hoja INT DEFAULT 1, "
                 "tintas INT DEFAULT 0, union_tipo VARCHAR(10) DEFAULT 'pegado', piezas_atado INT DEFAULT 25, "
                 "troquel_id INT, grabado_id INT, revision VARCHAR(10) DEFAULT 'A', aprobado TINYINT(1) DEFAULT 0, "
                 f"notas TEXT, activo TINYINT(1) DEFAULT 1, {CREADO}",
    "producto_materiales": f"{ID}, producto_id INT NOT NULL, material_id INT NOT NULL, consumo_por_caja DECIMAL(14,6) NOT NULL, "
                           "UNIQUE KEY u_pm (producto_id, material_id)",

    # ── comercial ──
    "cotizaciones": f"{ID}, folio VARCHAR(20) NOT NULL UNIQUE, cliente_id INT NOT NULL, producto_id INT NOT NULL, "
                    "cantidad INT NOT NULL, costo_total DECIMAL(14,2), precio_unitario DECIMAL(14,4), "
                    "precio_total DECIMAL(14,2), desglose TEXT, estado VARCHAR(20) NOT NULL DEFAULT 'borrador', "
                    f"vigencia DATE, usuario VARCHAR(80), {CREADO}",
    "pedidos": f"{ID}, folio VARCHAR(20) NOT NULL UNIQUE, cliente_id INT NOT NULL, producto_id INT NOT NULL, "
               "cotizacion_id INT, cantidad INT NOT NULL, precio_unitario DECIMAL(14,4) DEFAULT 0, orden_cliente VARCHAR(60), "
               "fecha_compromiso DATE NOT NULL, estado VARCHAR(20) NOT NULL DEFAULT 'confirmado', "
               f"embarcado INT NOT NULL DEFAULT 0, usuario VARCHAR(80), {CREADO}",

    # ── compras y almacén ──
    "ordenes_compra": f"{ID}, folio VARCHAR(20) NOT NULL UNIQUE, proveedor_id INT NOT NULL, material_id INT NOT NULL, "
                      "cantidad DECIMAL(14,3) NOT NULL, costo_unitario DECIMAL(12,4) DEFAULT 0, fecha_requerida DATE, "
                      f"recibido DECIMAL(14,3) NOT NULL DEFAULT 0, estado VARCHAR(20) NOT NULL DEFAULT 'abierta', {CREADO}",
    "lotes_material": f"{ID}, folio VARCHAR(20) NOT NULL UNIQUE, material_id INT NOT NULL, proveedor_id INT, orden_compra_id INT, "
                      "lote_proveedor VARCHAR(60), cantidad_inicial DECIMAL(14,3) NOT NULL, disponible DECIMAL(14,3) NOT NULL, "
                      "estado VARCHAR(20) NOT NULL DEFAULT 'cuarentena', fecha DATETIME NOT NULL",
    "movimientos": f"{ID}, material_id INT NOT NULL, lote_id INT NOT NULL, tipo VARCHAR(12) NOT NULL, "
                   "cantidad DECIMAL(14,3) NOT NULL, op_id INT, usuario VARCHAR(80), nota VARCHAR(255), "
                   "fecha DATETIME NOT NULL, INDEX i_op (op_id), INDEX i_mat (material_id)",

    # ── producción ──
    "ordenes_produccion": f"{ID}, folio VARCHAR(20) NOT NULL UNIQUE, pedido_id INT NOT NULL, producto_id INT NOT NULL, "
                          "cantidad INT NOT NULL, prioridad INT NOT NULL DEFAULT 3, estado VARCHAR(20) NOT NULL DEFAULT 'planeada', "
                          f"liberadas INT, usuario VARCHAR(80), {CREADO}, INDEX i_ped (pedido_id)",
    "op_materiales": f"{ID}, op_id INT NOT NULL, material_id INT NOT NULL, requerido DECIMAL(14,3) NOT NULL, "
                     "surtido DECIMAL(14,3) NOT NULL DEFAULT 0, UNIQUE KEY u_om (op_id, material_id)",
    "op_operaciones": f"{ID}, op_id INT NOT NULL, secuencia INT NOT NULL, proceso VARCHAR(20) NOT NULL, maquina_id INT, "
                      "operador VARCHAR(80), fecha_programada DATE, turno VARCHAR(10), estado VARCHAR(15) NOT NULL DEFAULT 'pendiente', "
                      "buenas INT NOT NULL DEFAULT 0, merma INT NOT NULL DEFAULT 0, inicio DATETIME, fin DATETIME, "
                      "INDEX i_op (op_id), INDEX i_fecha (fecha_programada)",
    "paros": f"{ID}, maquina_id INT NOT NULL, operacion_id INT, motivo VARCHAR(30) NOT NULL, detalle VARCHAR(255), "
             "usuario VARCHAR(80), inicio DATETIME NOT NULL, fin DATETIME",

    # ── calidad ──
    "inspecciones": f"{ID}, tipo VARCHAR(12) NOT NULL, op_id INT, lote_id INT, gramaje DECIMAL(8,2), humedad DECIMAL(5,2), "
                    "ect DECIMAL(6,2), bct_kgf DECIMAL(8,1), medidas_ok TINYINT(1), impresion_ok TINYINT(1), "
                    "union_ok TINYINT(1), resultado VARCHAR(12) NOT NULL, notas TEXT, inspector VARCHAR(80), fecha DATETIME NOT NULL",
    "no_conformidades": f"{ID}, folio VARCHAR(20) NOT NULL UNIQUE, op_id INT, lote_id INT, descripcion TEXT NOT NULL, "
                        "disposicion VARCHAR(20), estado VARCHAR(12) NOT NULL DEFAULT 'abierta', usuario VARCHAR(80), "
                        f"cerrada_en DATETIME, {CREADO}",
    "tareas": f"{ID}, titulo VARCHAR(120) NOT NULL, descripcion VARCHAR(1000), asignado VARCHAR(80) NOT NULL, vence DATE, "
              f"estado VARCHAR(12) NOT NULL DEFAULT 'pendiente', comentario VARCHAR(255), creado_por VARCHAR(80), "
              f"revisado_por VARCHAR(80), {CREADO}",
    "evidencia_meta": "adjunto_id INT PRIMARY KEY, seccion VARCHAR(12), clave CHAR(36)",
    "evidencia_partes": "clave CHAR(36) NOT NULL, n INT NOT NULL, usuario VARCHAR(80), datos LONGBLOB NOT NULL, PRIMARY KEY (clave, n)",
    "bitacora": f"{ID}, usuario VARCHAR(80), metodo VARCHAR(8), ruta VARCHAR(200), {CREADO}",
    "aprobaciones": f"{ID}, token VARCHAR(64) NOT NULL UNIQUE, producto_id INT NOT NULL, revision VARCHAR(10), "
                    f"estado VARCHAR(12) NOT NULL DEFAULT 'pendiente', nombre VARCHAR(80), comentario VARCHAR(500), "
                    f"vence DATETIME NOT NULL, respondido_en DATETIME, {CREADO}",
    "adjuntos": f"{ID}, entidad VARCHAR(20) NOT NULL, entidad_id INT NOT NULL, nombre VARCHAR(150), mime VARCHAR(40) NOT NULL, "
                f"contenido LONGBLOB NOT NULL, usuario VARCHAR(80), {CREADO}, INDEX i_ent (entidad, entidad_id)",

    # ── producto terminado y embarques ──
    "pt_movimientos": f"{ID}, pedido_id INT NOT NULL, producto_id INT NOT NULL, op_id INT, embarque_id INT, "
                      "cantidad INT NOT NULL, ubicacion VARCHAR(40), usuario VARCHAR(80), fecha DATETIME NOT NULL, "
                      "INDEX i_ped (pedido_id)",
    "embarques": f"{ID}, folio VARCHAR(20) NOT NULL UNIQUE, cliente_id INT NOT NULL, fecha DATE NOT NULL, transporte VARCHAR(100), "
                 "chofer VARCHAR(100), placas VARCHAR(20), estado VARCHAR(15) NOT NULL DEFAULT 'preparado', "
                 f"recibio VARCHAR(100), entregado_en DATETIME, usuario VARCHAR(80), {CREADO}",
    "embarque_lineas": f"{ID}, embarque_id INT NOT NULL, pedido_id INT NOT NULL, cantidad INT NOT NULL",

    # ── mantenimiento ──
    "mantenimientos": f"{ID}, folio VARCHAR(20) NOT NULL UNIQUE, maquina_id INT NOT NULL, tipo VARCHAR(12) NOT NULL, "
                      "descripcion TEXT NOT NULL, prioridad VARCHAR(10) DEFAULT 'media', estado VARCHAR(12) NOT NULL DEFAULT 'abierta', "
                      "responsable VARCHAR(80), solucion TEXT, plan_id INT, usuario VARCHAR(80), "
                      f"cerrada_en DATETIME, {CREADO}",
    "planes_preventivos": f"{ID}, maquina_id INT NOT NULL, actividad VARCHAR(200) NOT NULL, cada_dias INT NOT NULL, "
                          "proxima DATE NOT NULL, activo TINYINT(1) DEFAULT 1",
}


def crear_tablas(abrir_conexion):
    conn = abrir_conexion()
    try:
        with conn.cursor() as cur:
            for nombre, columnas in TABLAS.items():
                cur.execute(f"CREATE TABLE IF NOT EXISTS {nombre} ({columnas}) "
                            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        conn.commit()
        logger.info("Esquema verificado (%d tablas)", len(TABLAS))
    finally:
        conn.close()
