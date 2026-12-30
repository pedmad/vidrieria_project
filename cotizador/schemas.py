"""Esquemas Pydantic para la herramienta de presupuestos de Vidriería Central."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ConfiguracionHoja(BaseModel):
    """Datos fijos del membrete, textos legales y firmante del presupuesto."""

    nombre_negocio: str = Field(default="VIDRIERIA CENTRAL", min_length=1, max_length=120)
    ciudad_base: str = Field(default="Orizaba, Ver.", min_length=1, max_length=100)
    direccion: str = Field(
        default="Madero Norte, No. 510. Orizaba, Ver.",
        min_length=1,
        max_length=200,
    )
    telefonos: str = Field(
        default="272 72 5 3300 | 272 189 1304",
        min_length=1,
        max_length=120,
    )
    correo: str = Field(
        default="vidrieriacentral.orizaba@gmail.com",
        min_length=1,
        max_length=150,
    )
    frase_inicial_fija: str = Field(
        default="Por medio del presente pongo a su consideración la siguiente cotización de",
        min_length=1,
        max_length=300,
    )
    nota_condiciones: str = Field(
        default=(
            "Los precios indicados en este presupuesto, están sujetos a cambios en "
            "caso de presentarse incrementos en los costos de los materiales por parte "
            "de los proveedores. Cualquier ajuste será notificado oportunamente. "
            "Agradezco de antemano la oportunidad que nos brinda de trabajarles, quedo de usted."
        ),
        min_length=1,
        max_length=1000,
    )
    nombre_firmante: str = Field(
        default="LIC MARIAN CORONADO CARMONA",
        min_length=1,
        max_length=150,
    )
    mostrar_firma_por_defecto: bool = True
    tamano_hoja_por_defecto: Literal["carta", "a3"] = "carta"
    clientes_frecuentes: list[str] = Field(default_factory=list)

    @field_validator("clientes_frecuentes", mode="before")
    @classmethod
    def limpiar_clientes_frecuentes(cls, valor: list[str]) -> list[str]:
        if not isinstance(valor, list):
            return []
        vistos: set[str] = set()
        limpios: list[str] = []
        for item in valor:
            if not isinstance(item, str):
                continue
            texto = " ".join(item.split()).strip()
            clave = texto.casefold()
            if texto and clave not in vistos:
                vistos.add(clave)
                limpios.append(texto[:200])
        return limpios

    @field_validator(
        "nombre_negocio",
        "ciudad_base",
        "direccion",
        "telefonos",
        "correo",
        "frase_inicial_fija",
        "nota_condiciones",
        "nombre_firmante",
        mode="before",
    )
    @classmethod
    def recortar_espacios(cls, valor: str) -> str:
        if isinstance(valor, str):
            return valor.strip()
        return valor


class RenglonEntrada(BaseModel):
    """Concepto capturado en la tabla de presupuestos."""

    cantidad: Decimal = Field(gt=0, le=Decimal("99999"), description="Cantidad mayor a 0.")
    descripcion: str = Field(min_length=1, max_length=500, description="Descripción del concepto.")
    precio_unitario: Decimal = Field(ge=0, le=Decimal("99999999"), description="Precio unitario antes de IVA.")

    @field_validator("descripcion", mode="before")
    @classmethod
    def limpiar_descripcion(cls, valor: str) -> str:
        if isinstance(valor, str):
            return valor.strip()
        return valor


class RenglonCalculado(BaseModel):
    """Renglón con sus importes de línea calculados."""

    cantidad: Decimal
    cantidad_texto: str
    descripcion: str
    precio_unitario: Decimal
    importe: Decimal
    iva: Decimal
    total: Decimal


class PresupuestoEntrada(BaseModel):
    """Datos editables que captura el usuario para generar un presupuesto."""

    id_archivo: str | None = Field(
        default=None,
        description="Ruta relativa existente (ej. '2026-12/2026-12-28 - Nombre.pdf') si se edita uno guardado.",
    )
    nombre_archivo: str = Field(
        default="",
        max_length=160,
        description="Nombre descriptivo del archivo PDF (sin extensión).",
    )
    fecha_iso: date = Field(description="Fecha del presupuesto en formato AAAA-MM-DD.")
    dirigido_a: str = Field(min_length=1, max_length=200, description="Cliente o institución destinataria.")
    resumen_cotizacion: str = Field(
        default="",
        max_length=600,
        description="Texto breve que va después de 'la siguiente cotización de' (se autogenera si viene vacío).",
    )
    prefijo_resumen: str = Field(
        default="suministro e instalación de",
        max_length=120,
        description="Prefijo utilizado al autogenerar el párrafo de presentación.",
    )
    resumen_automatico: bool = True
    tamano_hoja: Literal["carta", "a3"] = "carta"
    renglones: list[RenglonEntrada] = Field(min_length=1, max_length=100)
    incluir_firma: bool = True
    incluir_nombre_firmante: bool = True

    @field_validator("nombre_archivo", "dirigido_a", "resumen_cotizacion", "prefijo_resumen", mode="before")
    @classmethod
    def limpiar_textos(cls, valor: str) -> str:
        if isinstance(valor, str):
            return valor.strip()
        return valor


class RenglonCalculoEntrada(BaseModel):
    """Concepto flexible mientras el usuario escribe en la tabla (un solo viaje)."""

    cantidad: Decimal = Field(default=Decimal("0"), ge=0, le=Decimal("99999"))
    descripcion: str = Field(default="", max_length=500)
    precio_unitario: Decimal = Field(default=Decimal("0"), ge=0, le=Decimal("99999999"))

    @field_validator("descripcion", mode="before")
    @classmethod
    def limpiar_descripcion(cls, valor: str) -> str:
        if isinstance(valor, str):
            return valor.strip()
        return valor


class PresupuestoCalculoEntrada(BaseModel):
    """Entrada flexible para calcular totales, letras y resumen en un solo viaje."""

    id_archivo: str | None = None
    nombre_archivo: str = Field(default="", max_length=160)
    fecha_iso: date = Field(default_factory=date.today)
    dirigido_a: str = Field(default="DESTINATARIO", max_length=200)
    resumen_cotizacion: str = Field(default="", max_length=600)
    prefijo_resumen: str = Field(default="suministro e instalación de", max_length=120)
    resumen_automatico: bool = True
    tamano_hoja: Literal["carta", "a3"] = "carta"
    renglones: list[RenglonCalculoEntrada] = Field(default_factory=list, max_length=100)
    incluir_firma: bool = True
    incluir_nombre_firmante: bool = True

    @field_validator("nombre_archivo", "dirigido_a", "resumen_cotizacion", "prefijo_resumen", mode="before")
    @classmethod
    def limpiar_textos(cls, valor: str) -> str:
        if isinstance(valor, str):
            return valor.strip()
        return valor


class PresupuestoCalculado(BaseModel):
    """Presupuesto completo listo para vista previa, JSON y generación de PDF."""

    id_archivo: str | None = None
    nombre_archivo: str
    fecha_iso: date
    fecha_formateada: str
    dirigido_a: str
    resumen_cotizacion: str
    prefijo_resumen: str = "suministro e instalación de"
    resumen_automatico: bool = True
    tamano_hoja: Literal["carta", "a3"] = "carta"
    renglones: list[RenglonCalculado]
    importe_subtotal: Decimal
    iva_total: Decimal
    total: Decimal
    total_formateado: str
    total_en_letras: str
    incluir_firma: bool
    incluir_nombre_firmante: bool


class RenglonResumenEntrada(BaseModel):
    """Renglón flexible usado mientras el usuario escribe para autogenerar el resumen."""

    cantidad: Decimal = Field(default=Decimal("1"), ge=0)
    descripcion: str = Field(default="", max_length=500)
    precio_unitario: Decimal = Field(default=Decimal("0"), ge=0)

    @field_validator("descripcion", mode="before")
    @classmethod
    def limpiar_descripcion(cls, valor: str) -> str:
        if isinstance(valor, str):
            return valor.strip()
        return valor


class SolicitudResumenEntrada(BaseModel):
    """Entrada para autogenerar el párrafo de presentación a partir de conceptos."""

    renglones: list[RenglonResumenEntrada] = Field(default_factory=list)
    prefijo: str = Field(default="suministro e instalación de", max_length=120)


class ResultadoResumenSalida(BaseModel):
    """Resumen en español natural y lista de objetos detectados."""

    resumen: str
    objetos_detectados: list[str]


class CalculoProductoRapidoEntrada(BaseModel):
    """Entrada sencilla para estimar un concepto a partir de medidas."""

    tipo_producto: str = Field(default="Ventana", min_length=1, max_length=80)
    ancho: Decimal = Field(gt=0, description="Ancho de la pieza.")
    alto: Decimal = Field(gt=0, description="Alto de la pieza.")
    unidad: Literal["cm", "m"] = "cm"
    cantidad: Decimal = Field(default=Decimal("1"), gt=0, le=Decimal("9999"))
    detalle_material: str = Field(default="", max_length=250)
    modo_precio: Literal["por_m2", "por_pieza"] = "por_m2"
    precio_base: Decimal = Field(ge=0, le=Decimal("99999999"))
    porcentaje_merma: Decimal = Field(default=Decimal("0"), ge=0, le=Decimal("100"))

    @field_validator("tipo_producto", "detalle_material", mode="before")
    @classmethod
    def limpiar_campos(cls, valor: str) -> str:
        if isinstance(valor, str):
            return valor.strip()
        return valor


class CalculoProductoRapidoSalida(BaseModel):
    """Resultado listo para añadir como renglón al presupuesto actual."""

    ancho_cm: Decimal
    alto_cm: Decimal
    area_unitaria_m2: Decimal
    area_con_merma_m2: Decimal
    precio_unitario_sugerido: Decimal
    importe_estimado: Decimal
    renglon_sugerido: RenglonEntrada


class RenombrarPresupuestoEntrada(BaseModel):
    """Solicitud para cambiar el nombre visible de un archivo PDF guardado."""

    id_archivo: str = Field(min_length=1)
    nuevo_nombre: str = Field(min_length=1, max_length=160)


class ResumenArchivoGuardado(BaseModel):
    """Entrada mostrada en el visualizador de presupuestos guardados."""

    id_archivo: str
    carpeta: str
    nombre_pdf: str
    nombre_sin_extension: str
    fecha_iso: str
    mes_clave: str
    dirigido_a: str
    resumen_cotizacion: str
    total: str | None = None
    total_numero: float | None = None
    cantidad_renglones: int | None = None
    editable: bool
    tamano_bytes: int
    url_pdf: str


class AbrirCarpetaEntrada(BaseModel):
    """Carpeta opcional dentro de Presupuestos/ que se abrirá en el Explorador."""

    carpeta: str | None = None
