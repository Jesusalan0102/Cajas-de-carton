# Procesos de una planta mediana de cajas de cartón corrugado

## Flujo principal

| # | Proceso | Quién | Qué controla el sistema |
|---|---|---|---|
| 1 | Alta de cliente y **ficha técnica** (medidas, flauta, material, tintas, troquel, grabado) | Ventas / Diseño | Calcula la lámina desplegada de cajas ranuradas |
| 2 | **Muestra** aprobada por el cliente | Diseño | Sin aprobación no se levantan pedidos |
| 3 | **Cotización** (material, tinta, conversión, preparación, herramental, indirectos, margen) | Ventas | Área, peso y compresión estimada (BCT) |
| 4 | **Pedido** con fecha compromiso | Ventas | Marca atrasos |
| 5 | **Orden de producción** con ruta y materiales | Planeación | No permite producir de más por el mismo pedido |
| 6 | **Compra y recepción** de materia prima por lote | Almacén | El lote entra en cuarentena |
| 7 | **Inspección de recepción** | Calidad | Libera o rechaza el lote |
| 8 | **Surtido** a la orden (primeras entradas, primeras salidas) | Almacén | Sin material completo no arranca la producción |
| 9 | **Programación** por máquina, operador, fecha y turno | Planeación | La máquina debe corresponder al proceso |
| 10 | **Producción**: corrugado (si hay) → impresión → ranurado o suaje → pegado o grapado → amarrado | Operadores | Orden de la ruta, buenas, merma, paros, golpes de herramental |
| 11 | **Inspección final** | Calidad | Solo lo aprobado entra a producto terminado |
| 12 | **Embarque, remisión y entrega** | Almacén | No embarca más de lo que hay |

## Procesos de apoyo

- **No conformidades**: retrabajo, desecho, concesión, devolución o corrección en proceso.
- **Mantenimiento**: correctivo (cualquiera reporta) y preventivo por calendario.
- **Asistencia** con GPS, horarios y usuarios por rol.
- **Indicadores**: OEE por máquina, merma, paros, entregas a tiempo, material por pedir.
- **Trazabilidad**: por orden, lote de materia prima o embarque.

## Orden de arranque

1. Materiales (con costo, gramaje, ECT y existencia mínima), máquinas y usuarios.
2. Clientes, proveedores, troqueles/grabados y fichas técnicas.
3. Inventario inicial (Almacén, solo administrador).
4. Geocerca y horarios en Asistencia.

## Datos que hay que ajustar a la planta

- Calibres por flauta, ceja y refile: `backend/cajas/calculo.py`. Son valores de partida.
- Costos por defecto de la cotización (tinta, conversión, preparación, indirectos, margen).
- La compresión BCT es una estimación (McKee); confírmala con pruebas de laboratorio.

## Lo que esta versión no incluye

- Facturación electrónica (CFDI), cuentas por cobrar, contabilidad y nómina.
- Optimización de cortes en la corrugadora (trim).
- Respaldo automático a OneDrive, notificaciones push y video de evidencia (existían en el sistema de reefers).
