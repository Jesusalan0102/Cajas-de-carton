# Levantar la app

Necesitas dos cosas: una base de datos **nueva** (MySQL, MariaDB o TiDB) y un servidor para la aplicación.

## A. En internet: Render + TiDB Cloud

### 1. Base de datos
En TiDB Cloud abre tu clúster → **SQL Editor** y ejecuta:

```sql
CREATE DATABASE jass_cajas;
```

No uses la base del sistema de reefers. En **Connect** copia *host*, *usuario* y *contraseña*.

### 2. Aplicación
1. En Render: **New → Blueprint**, elige el repositorio `Cajas-de-carton` (rama `main`).
2. Captura `DB_HOST`, `DB_USER` y `DB_PASSWORD`. Lo demás ya viene en `render.yaml`.
3. **Apply** y espera a que el servicio quede *Live*.

### 3. Primer ingreso
1. En el servicio → **Environment**, copia el valor de `SETUP_TOKEN`.
2. Abre `https://TU-SERVICIO.onrender.com/setup`, pega ese código y crea la empresa y el administrador.
3. Agrega la variable `APP_BASE_URL` con la dirección del servicio (la usa el QR de asistencia).

El plan gratuito de Render se duerme tras un rato sin visitas: la primera carga tarda cerca de un minuto.

## B. En una computadora de la planta (Docker)

```bash
git clone https://github.com/Jesusalan0102/Cajas-de-carton.git
cd Cajas-de-carton
cp .env.example .env      # llena DB_PASSWORD, DB_ROOT_PASSWORD y SECRET_KEY; pon LICENSE_REQUIRED=0
docker compose up -d --build
docker compose logs app | grep "Código de instalación"
```

Abre `http://localhost:8000/setup`. Para usar cámara y GPS desde celulares hace falta HTTPS con un dominio:
ver [INSTALACION.md](INSTALACION.md).

## Después de entrar

Sigue el «Orden de arranque» de [PROCESOS.md](PROCESOS.md).
