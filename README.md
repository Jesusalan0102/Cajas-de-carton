# JASS Trace — Planta de cajas de cartón

Operación completa de una fábrica mediana de cajas de cartón corrugado: cotización, pedidos, fichas técnicas, compras,
almacén por lotes, planeación, producción en piso, calidad, embarques, mantenimiento, asistencia e indicadores.

Sistema para la operación de una planta de cartón.
El detalle de los procesos está en [docs/PROCESOS.md](docs/PROCESOS.md) y cómo ponerla en marcha en [docs/LEVANTAR.md](docs/LEVANTAR.md).

> **Usa una base de datos nueva y vacía.** Las tablas se crean solas al arrancar. No apuntes esta rama a la base del
> sistema de reefers: hay tablas con el mismo nombre (`users`, `horarios`, …).

## Instalar con Docker

```bash
cp .env.example .env            # llena los valores OBLIGATORIOS
docker compose up -d --build
docker compose logs app | grep "Código de instalación"
```

Abre `http://localhost:8000/setup`. Con licencia (`LICENSE_REQUIRED=1`) necesitas un serial: ver
[docs/LICENCIAS.md](docs/LICENCIAS.md). Para usarla sin licencia, pon `LICENSE_REQUIRED=0`.

## Sin Docker (desarrollo o Render)

```bash
pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
bash backend/start.sh
```

En Render: crea un servicio **nuevo** desde esta rama, con comando de arranque `bash backend/start.sh`.

## Datos de ejemplo (solo en una instalación de pruebas)

```bash
python herramientas/datos_demo.py http://localhost:9000 usuario contraseña
```

## Roles

Administrador, Dirección (solo lectura), Ventas, Diseño, Planeación, Compras y almacén, Calidad, Jefe de producción y
Operador.

## Pruebas

```bash
pip install -r backend/requirements-dev.txt
cd backend && python -m pytest -q
# flujo completo, contra una base MySQL/MariaDB vacía:
JASS_TEST_DB=1 DB_HOST=127.0.0.1 DB_USER=… DB_PASSWORD=… DB_NAME=… python -m pytest tests/test_integracion_bd.py
```

## Estructura

```
backend/cajas/        procesos de la planta (un archivo por área), cálculos y esquema
backend/static/       planta.js y planta.css (pantallas)
backend/asistencia/   asistencia con GPS y horarios
backend/routers/      sesión, usuarios y licencia
```
