from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
import uvicorn
import os
from dotenv import load_dotenv
import logging
load_dotenv()

# Si JASS_ENFORCE_SECRETS=1 (Docker), no arranca con una SECRET_KEY de ejemplo o corta.
from arranque import verificar_secretos
verificar_secretos()
logging.basicConfig(level=logging.INFO, format='%(levelname)s [%(name)s]: %(message)s')
logger = logging.getLogger(__name__)

# ── Sentry (monitoreo de errores) ─────────────────────────────────────────────
# Se activa solo si existe SENTRY_DSN en el entorno; en local sin la variable
# simplemente no hace nada (no truena, no manda datos a ningún lado).
SENTRY_DSN = os.getenv("SENTRY_DSN")
if SENTRY_DSN:
    import sentry_sdk
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=os.getenv("SENTRY_ENVIRONMENT", "production"),
        release=os.getenv("SENTRY_RELEASE"),  # opcional: p.ej. el SHA del commit
        # % de requests para las que se guarda traza de performance.
        # 0.2 = 20% es un punto de partida razonable para no gastar cuota gratis
        # de un proyecto de este tamaño; se puede subir/bajar desde el .env.
        traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.2")),
        send_default_pii=False,  # no mandar datos personales de usuarios por defecto
    )
    logger.info("Sentry inicializado (environment=%s)", os.getenv("SENTRY_ENVIRONMENT", "production"))
else:
    sentry_sdk = None
    logger.info("SENTRY_DSN no configurado — monitoreo de errores desactivado")

# ── Autenticación ────────────────────────────────────────────────────────────
from routers.auth_router import router as auth_router
from routers.auth_router import refresh_router

# ── Licencia / activación por serial (ver licencia.py) ────────────────────────
from routers.licencia_router import router as licencia_router
from licencia import middleware_licencia

# ── Operación de la planta de cartón (ver cajas/) ─────────────────────────────
from cajas import almacen, calidad, catalogos, comercial, embarques, mantenimiento, produccion, reportes, tareas, evidencias, extras
from cajas.paginas import router as paginas_router
from routers.usuarios_router import router as usuarios_router

# ── Asistencia / QR ──────────────────────────────────────────────────────────
from asistencia.routes          import router as asistencia_router
from asistencia.horarios_routes import router as horarios_router
from asistencia.paginas         import router as asistencia_paginas

# ── DB ───────────────────────────────────────────────────────────────────────
from db import init_db

app = FastAPI(
    title="JASS Trace API",
    version="3.0",
    description="JASS Trace — API REST"
)

# La licencia se revisa dentro de CORS: así incluso las respuestas 403 de "licencia requerida"
# llevan los encabezados CORS. Solo actúa si LICENSE_REQUIRED=1 (por defecto no hace nada).
from starlette.middleware.base import BaseHTTPMiddleware
app.add_middleware(BaseHTTPMiddleware, dispatch=extras.middleware_bitacora)
app.add_middleware(BaseHTTPMiddleware, dispatch=middleware_licencia)
# Marca del cliente (nombre, logo, colores) aplicada a las páginas HTML. Ver marca.py.
from marca import middleware_marca
app.add_middleware(BaseHTTPMiddleware, dispatch=middleware_marca)
# Instalación nueva (sin usuarios): la portada y /app llevan al asistente /setup. Ver setup_inicial.py.
from setup_inicial import middleware_setup
app.add_middleware(BaseHTTPMiddleware, dispatch=middleware_setup)

# ── Manejador global de errores ───────────────────────────────────────────────
# Sin esto, cualquier excepción no controlada (p.ej. la BD rechaza un INSERT
# por un tipo de dato/ENUM no actualizado) regresa el 500 de texto plano de
# Starlette -- el frontend hace res.json() sobre eso y truena con un
# "Unexpected token... is not valid JSON" que no dice nada del error real.
# Con esto, cualquier crash no controlado sigue devolviendo JSON, así se
# puede leer el mensaje real en la consola del navegador en vez de adivinar.
@app.exception_handler(Exception)
async def manejador_global_de_errores(request: Request, exc: Exception):
    logger.error(f"Error no controlado en {request.method} {request.url.path}: {exc}", exc_info=True)
    # Como este handler intercepta la excepción antes de que llegue al
    # middleware ASGI, la captura automática de Sentry nunca se dispara sola;
    # hay que mandarle el error explícitamente para que aparezca en el dashboard.
    if sentry_sdk is not None:
        with sentry_sdk.push_scope() as scope:
            scope.set_context("request", {
                "method": request.method,
                "path": request.url.path,
                "query": str(request.query_params),
            })
            sentry_sdk.capture_exception(exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Error interno del servidor. Revisa el registro."}
    )

# ── Registro de routers ───────────────────────────────────────────────────────
app.include_router(auth_router,          prefix="/api/auth",     tags=["auth"])
app.include_router(refresh_router,       prefix="/api/auth",     tags=["auth"])

# Activación por serial: /activar y /api/licencia/*
app.include_router(licencia_router)

app.include_router(paginas_router)
app.include_router(asistencia_paginas)
app.include_router(usuarios_router)
for _modulo in (catalogos, comercial, almacen, produccion, tareas, evidencias, extras, calidad, embarques, mantenimiento, reportes):
    app.include_router(_modulo.router)

app.include_router(asistencia_router,    prefix="/api")
app.include_router(horarios_router)

# ── Archivos estáticos (iconos, manifest, sw.js) ──────────────────────────────
# El manifiesto lleva el nombre del cliente: su ruta debe registrarse ANTES del montaje de /static.
import marca
app.include_router(marca.router_manifest)
app.include_router(marca.router)
import setup_inicial
app.include_router(setup_inicial.router)
import pathlib
_STATIC_DIR = pathlib.Path(__file__).parent / "static"
if _STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

# sw.js debe estar en la raíz para que el Service Worker controle todo /app/*
@app.get("/sw.js", include_in_schema=False)
async def service_worker():
    sw_path = _STATIC_DIR / "sw.js"
    return FileResponse(str(sw_path), media_type="application/javascript")

# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/api/health")
async def root():
    return {"message": "API JASS Trace funcionando 🚀", "version": "3.0"}

# ── Startup ───────────────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup_event():
    init_db()
    setup_inicial.anunciar_si_hace_falta()

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 9000)))


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    from fastapi.responses import FileResponse
    return FileResponse(_STATIC_DIR / "sw.js", media_type="application/javascript")
