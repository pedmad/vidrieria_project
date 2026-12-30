"""Punto de entrada de la herramienta de presupuestos de Vidriería Central."""

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from cotizador.almacenamiento import asegurar_carpeta_base
from cotizador.router import router as presupuestos_router
from cotizador.rutas import obtener_directorio_static

STATIC_DIR = obtener_directorio_static()

asegurar_carpeta_base()

app = FastAPI(
    title="Vidriería Central — Presupuestos",
    description="Herramienta local para generar, calcular y organizar presupuestos en PDF.",
    version="1.0.0",
)


@app.middleware("http")
async def evitar_cache_interfaz(request: Request, call_next):
    """Evita mezclar versiones HTML/JS/CSS y cachea activos fijos (logo y firma)."""
    response = await call_next(request)
    ruta = request.url.path
    if ruta == "/" or ruta.endswith((".js", ".css", ".html")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    elif ruta.startswith("/static/assets/"):
        response.headers["Cache-Control"] = "public, max-age=86400"
    return response

app.include_router(presupuestos_router)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def servir_inicio() -> FileResponse:
    """Entrega la interfaz principal Fluent Design."""
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/salud", tags=["Sistema"])
def verificar_salud() -> dict[str, str]:
    """Comprobación rápida de estado del servidor."""
    return {"estado": "ok", "servicio": "Vidriería Central — Presupuestos"}
