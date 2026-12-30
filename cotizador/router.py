"""Endpoints FastAPI para cotización, generación de PDF y gestión de carpetas."""

from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.responses import FileResponse

from cotizador import almacenamiento
from cotizador.calculos import (
    calcular_presupuesto,
    calcular_producto_rapido,
    generar_resumen_conceptos,
)
from cotizador.pdf_service import generar_pdf_bytes
from cotizador.schemas import (
    AbrirCarpetaEntrada,
    CalculoProductoRapidoEntrada,
    CalculoProductoRapidoSalida,
    ConfiguracionHoja,
    PresupuestoCalculado,
    PresupuestoCalculoEntrada,
    PresupuestoEntrada,
    RenombrarPresupuestoEntrada,
    ResultadoResumenSalida,
    ResumenArchivoGuardado,
    SolicitudResumenEntrada,
)

router = APIRouter(prefix="/api", tags=["Presupuestos"])


@router.post("/cotizador/generar-resumen", response_model=ResultadoResumenSalida)
def post_generar_resumen(datos: SolicitudResumenEntrada) -> ResultadoResumenSalida:
    """Autogenera el párrafo de presentación a partir de los conceptos capturados."""
    resumen, objetos = generar_resumen_conceptos(
        [(r.cantidad, r.descripcion) for r in datos.renglones],
        prefijo=datos.prefijo,
    )
    return ResultadoResumenSalida(resumen=resumen, objetos_detectados=objetos)


@router.post("/cotizador/calcular", response_model=PresupuestoCalculado)
def post_calcular(datos: PresupuestoCalculoEntrada) -> PresupuestoCalculado:
    """Calcula importes, IVA (16%), total, letras y resumen en un solo viaje."""
    config = almacenamiento.cargar_configuracion_hoja()
    return calcular_presupuesto(datos, ciudad_base=config.ciudad_base)


@router.post("/cotizador/producto-rapido", response_model=CalculoProductoRapidoSalida)
def post_producto_rapido(datos: CalculoProductoRapidoEntrada) -> CalculoProductoRapidoSalida:
    """Estima un concepto por ancho × alto para insertarlo al presupuesto."""
    try:
        return calcular_producto_rapido(datos)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/cotizador/vista-previa-pdf")
def post_vista_previa_pdf(datos: PresupuestoEntrada) -> Response:
    """Genera y devuelve el PDF en memoria para descarga o impresión directa."""
    config = almacenamiento.cargar_configuracion_hoja()
    calculado = calcular_presupuesto(datos, ciudad_base=config.ciudad_base)
    pdf_bytes = generar_pdf_bytes(calculado, config)
    nombre_seguro = almacenamiento.sanitizar_nombre_archivo(calculado.nombre_archivo)
    nombre_descarga = f"{calculado.fecha_iso.isoformat()} - {nombre_seguro}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre_descarga)}"
        },
    )


@router.get("/configuracion-hoja", response_model=ConfiguracionHoja)
def get_configuracion_hoja() -> ConfiguracionHoja:
    """Devuelve los datos fijos actuales de la hoja de Vidriería Central."""
    return almacenamiento.cargar_configuracion_hoja()


@router.put("/configuracion-hoja", response_model=ConfiguracionHoja)
def put_configuracion_hoja(config: ConfiguracionHoja) -> ConfiguracionHoja:
    """Actualiza los datos fijos del membrete, condiciones o firmante."""
    return almacenamiento.guardar_configuracion_hoja(config)


@router.get("/presupuestos", response_model=list[ResumenArchivoGuardado])
def get_presupuestos() -> list[ResumenArchivoGuardado]:
    """Lista todos los PDFs reales dentro de la carpeta Presupuestos/."""
    return almacenamiento.listar_presupuestos()


@router.get("/presupuestos/archivo")
def get_archivo_pdf(
    id: str = Query(..., description="Ruta relativa dentro de Presupuestos/."),
    descargar: bool = Query(default=False),
) -> FileResponse:
    """Sirve un PDF real para el visor integrado o para descarga directa."""
    try:
        ruta = almacenamiento.obtener_ruta_pdf(id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    disposicion = "attachment" if descargar else "inline"
    return FileResponse(
        path=str(ruta),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"{disposicion}; filename*=UTF-8''{quote(ruta.name)}"
        },
    )


@router.get("/presupuestos/detalle")
def get_detalle_presupuesto(id: str = Query(...)) -> dict:
    """Carga los datos editables (JSON) de un presupuesto guardado."""
    try:
        return almacenamiento.obtener_detalle_presupuesto(id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/presupuestos/guardar", response_model=ResumenArchivoGuardado)
def post_guardar_presupuesto(datos: PresupuestoEntrada) -> ResumenArchivoGuardado:
    """Genera el PDF y lo guarda junto con su JSON en Presupuestos/AAAA-MM/."""
    config = almacenamiento.cargar_configuracion_hoja()
    calculado = calcular_presupuesto(datos, ciudad_base=config.ciudad_base)
    pdf_bytes = generar_pdf_bytes(calculado, config)
    return almacenamiento.guardar_presupuesto(calculado, pdf_bytes)


@router.patch("/presupuestos/renombrar", response_model=ResumenArchivoGuardado)
def patch_renombrar_presupuesto(datos: RenombrarPresupuestoEntrada) -> ResumenArchivoGuardado:
    """Cambia el nombre del PDF real en disco y de su archivo JSON asociado."""
    try:
        return almacenamiento.renombrar_presupuesto(datos.id_archivo, datos.nuevo_nombre)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/presupuestos")
def delete_presupuesto(id: str = Query(...)) -> dict[str, str]:
    """Elimina un presupuesto guardado de la carpeta Presupuestos/."""
    try:
        almacenamiento.eliminar_presupuesto(id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"estado": "eliminado"}


@router.post("/presupuestos/abrir-carpeta")
def post_abrir_carpeta(datos: AbrirCarpetaEntrada | None = None) -> dict[str, str]:
    """Abre la carpeta de presupuestos en el Explorador de Windows."""
    try:
        ruta = almacenamiento.abrir_carpeta_en_explorador(datos.carpeta if datos else None)
        return {"estado": "abierta", "ruta": ruta}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"No se pudo abrir la carpeta: {exc}") from exc
