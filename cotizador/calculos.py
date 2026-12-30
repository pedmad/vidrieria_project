"""Lógica financiera exacta con Decimal y utilidades de formato para presupuestos."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import re
import unicodedata

from cotizador.numeros_letras import numero_a_letras_mxn
from cotizador.schemas import (
    CalculoProductoRapidoEntrada,
    CalculoProductoRapidoSalida,
    PresupuestoCalculado,
    PresupuestoCalculoEntrada,
    PresupuestoEntrada,
    RenglonCalculado,
    RenglonEntrada,
)

TASA_IVA = Decimal("0.16")
CENTAVOS = Decimal("0.01")

# Catálogo ampliado de objetos base (frases compuestas primero para mayor prioridad):
# (patrón_normalizado, singular, plural, género: 'm' | 'f' | 'incontable', categoría)
_OBJETOS_BASE: tuple[tuple[str, str, str, str, str], ...] = (
    # Aberturas y estructuras (compuestos primero)
    ("cancel de bano", "cancel de baño", "canceles de baño", "m", "abertura"),
    ("mesa de cristal", "mesa de cristal", "mesas de cristal", "f", "abertura"),
    ("perfil de aluminio", "perfil de aluminio", "perfiles de aluminio", "m", "insumo"),
    ("cinta doble cara", "cinta doble cara", "cinta doble cara", "incontable", "insumo"),
    ("brazo hidraulico", "brazo hidráulico", "brazos hidráulicos", "m", "insumo"),
    ("ventana", "ventana", "ventanas", "f", "abertura"),
    ("puerta", "puerta", "puertas", "f", "abertura"),
    ("canceleria", "cancelería", "cancelería", "incontable", "abertura"),
    ("cancel", "cancel", "canceles", "m", "abertura"),
    ("porton", "portón", "portones", "m", "abertura"),
    ("fijo", "fijo", "fijos", "m", "abertura"),
    ("domo", "domo", "domos", "m", "abertura"),
    ("barandal", "barandal", "barandales", "m", "abertura"),
    ("mampara", "mampara", "mamparas", "f", "abertura"),
    ("mosquitero", "mosquitero", "mosquiteros", "m", "abertura"),
    ("vitrina", "vitrina", "vitrinas", "f", "abertura"),
    ("fachada", "fachada", "fachadas", "f", "abertura"),
    ("tragaluz", "tragaluz", "tragaluces", "m", "abertura"),
    ("celosia", "celosía", "celosías", "f", "abertura"),
    ("louver", "louver", "louvers", "m", "abertura"),
    ("pergola", "pérgola", "pérgolas", "f", "abertura"),
    ("marquesina", "marquesina", "marquesinas", "f", "abertura"),
    ("antepecho", "antepecho", "antepechos", "m", "abertura"),
    ("division", "división", "divisiones", "f", "abertura"),
    ("cubierta", "cubierta", "cubiertas", "f", "abertura"),
    ("repisa", "repisa", "repisas", "f", "abertura"),
    ("pecera", "pecera", "peceras", "f", "abertura"),
    # Cristales, espejos y películas
    ("espejo", "espejo", "espejos", "m", "cristal"),
    ("pelicula", "película", "películas", "f", "cristal"),
    ("cristal", "cristal", "cristales", "m", "cristal"),
    ("vidrio", "vidrio", "vidrios", "m", "cristal"),
    ("luna", "luna", "lunas", "f", "cristal"),
    ("acrilico", "acrílico", "acrílicos", "m", "cristal"),
    ("policarbonato", "policarbonato", "policarbonato", "incontable", "cristal"),
    ("duovent", "duovent", "duovent", "incontable", "cristal"),
    # Insumos y herrajes
    ("silicon", "silicón", "silicón", "incontable", "insumo"),
    ("sellador", "sellador", "sellador", "incontable", "insumo"),
    ("aluminio", "aluminio", "aluminio", "incontable", "insumo"),
    ("cierrapuertas", "cierrapuertas", "cierrapuertas", "m", "insumo"),
    ("marco", "marco", "marcos", "m", "insumo"),
    ("riel", "riel", "rieles", "m", "insumo"),
    ("chambrana", "chambrana", "chambranas", "f", "insumo"),
    ("zoclo", "zoclo", "zoclos", "m", "insumo"),
    ("cerco", "cerco", "cercos", "m", "insumo"),
    ("traslape", "traslape", "traslapes", "m", "insumo"),
    ("carretilla", "carretilla", "carretillas", "f", "insumo"),
    ("chapa", "chapa", "chapas", "f", "insumo"),
    ("cerradura", "cerradura", "cerraduras", "f", "insumo"),
    ("jaladera", "jaladera", "jaladeras", "f", "insumo"),
    ("bisagra", "bisagra", "bisagras", "f", "insumo"),
    ("herraje", "herraje", "herrajes", "m", "insumo"),
    ("empaque", "empaque", "empaques", "m", "insumo"),
    ("vinil", "vinil", "vinil", "incontable", "insumo"),
    ("felpa", "felpa", "felpa", "incontable", "insumo"),
    # Servicios
    ("mantenimiento", "mantenimiento", "mantenimiento", "incontable", "servicio"),
    ("reparacion", "reparación", "reparación", "incontable", "servicio"),
    ("desmontaje", "desmontaje", "desmontaje", "incontable", "servicio"),
)

# Calificadores de apertura para aberturas: (regex, ms, fs, mp, fp)
_CALIFICADORES_APERTURA: tuple[tuple[str, str, str, str, str], ...] = (
    (r"\bcorrediz[oa]s?\b", "corredizo", "corrediza", "corredizos", "corredizas"),
    (r"\babatibles?\b", "abatible", "abatible", "abatibles", "abatibles"),
    (r"\bproyectables?\b", "proyectable", "proyectable", "proyectables", "proyectables"),
    (r"\bplegadiz[oa]s?\b", "plegadizo", "plegadiza", "plegadizos", "plegadizas"),
    (r"\boscilobatientes?\b", "oscilobatiente", "oscilobatiente", "oscilobatientes", "oscilobatientes"),
    (r"\bautomatic[oa]s?\b", "automático", "automática", "automáticos", "automáticas"),
)

# Tipos/acabados de cristal: (regex, ms, fs, mp, fp, incluir_en_abertura_con_cristal)
_CALIFICADORES_CRISTAL: tuple[tuple[str, str, str, str, str, bool], ...] = (
    (r"\btemplad[oa]s?\b", "templado", "templada", "templados", "templadas", True),
    (r"\besmerilad[oa]s?\b", "esmerilado", "esmerilada", "esmerilados", "esmeriladas", True),
    (r"\blaminad[oa]s?\b", "laminado", "laminada", "laminados", "laminadas", True),
    (r"\bfiltrasol\b", "filtrasol", "filtrasol", "filtrasol", "filtrasol", True),
    (r"\btintex\b", "tintex", "tintex", "tintex", "tintex", True),
    (r"\breflecta\b", "reflecta", "reflecta", "reflecta", "reflecta", True),
    (r"\bduovent\b", "duovent", "duovent", "duovent", "duovent", True),
    (r"\bahumad[oa]s?\b", "ahumado", "ahumada", "ahumados", "ahumadas", True),
    (r"\bsatinad[oa]s?\b", "satinado", "satinada", "satinados", "satinadas", True),
    (r"\bde seguridad\b", "de seguridad", "de seguridad", "de seguridad", "de seguridad", True),
    (r"\bbiselad[oa]s?\b", "biselado", "biselada", "biselados", "biseladas", False),
    (r"\bpolarizad[oa]s?\b", "polarizado", "polarizada", "polarizados", "polarizadas", False),
    (r"\bcon luz led\b", "con luz led", "con luz led", "con luz led", "con luz led", False),
    (r"\boscur[oa]s?\b", "oscuro", "oscura", "oscuros", "oscuras", False),
    (r"\bclar[oa]s?\b", "claro", "clara", "claros", "claras", False),
    (r"\bincolor[oa]s?\b", "incoloro", "incolora", "incoloros", "incoloras", False),
)

def _normalizar_busqueda(texto: str) -> str:
    """Pasa a minúsculas y quita acentos para comparar palabras clave de forma segura."""
    descompuesto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(ch for ch in descompuesto if not unicodedata.combining(ch))


def _compilar_objetos_base() -> tuple[tuple[re.Pattern[str], str, str, str, str], ...]:
    """Precompila una sola vez los patrones de objetos en singular y plural."""
    compilados: list[tuple[re.Pattern[str], str, str, str, str]] = []
    for patron, singular, plural, genero, categoria in _OBJETOS_BASE:
        plu_norm = _normalizar_busqueda(plural)
        if patron == plu_norm:
            expresion = rf"\b{re.escape(patron)}\b"
        else:
            expresion = rf"\b(?:{re.escape(patron)}|{re.escape(plu_norm)})\b"
        compilados.append((re.compile(expresion), singular, plural, genero, categoria))
    return tuple(compilados)


_OBJETOS_BASE_COMPILADOS = _compilar_objetos_base()

_CALIFICADORES_APERTURA_COMPILADOS: tuple[tuple[re.Pattern[str], str, str, str, str], ...] = tuple(
    (re.compile(regex), ms, fs, mp, fp)
    for regex, ms, fs, mp, fp in _CALIFICADORES_APERTURA
)

_CALIFICADORES_CRISTAL_COMPILADOS: tuple[tuple[re.Pattern[str], str, str, str, str, bool], ...] = tuple(
    (re.compile(regex), ms, fs, mp, fp, en_abertura)
    for regex, ms, fs, mp, fp, en_abertura in _CALIFICADORES_CRISTAL
)

_RE_MENCIONA_CRISTAL = re.compile(r"\b(?:cristal(?:es)?|vidrios?)\b")

_RE_MEDIDAS = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:cm|mm|m|m2|m²|pulgadas|pulg|\")?\s*[x×]\s*\d+(?:\.\d+)?\s*(?:cm|mm|m|m2|m²|pulgadas|pulg|\")?\b",
    re.IGNORECASE,
)
_RE_PARENTESIS = re.compile(r"\([^)]*\)")
_RE_NO_LETRAS_ES = re.compile(r"[^A-Za-zÁÉÍÓÚáéíóúÑñÜü\s]")
_RE_ESPACIOS = re.compile(r"\s+")
_RE_PALABRAS_VACIAS_FIN = re.compile(
    r"(?:\s+\b(?:de|del|en|con|para|y|e|a|al|la|el|los|las|tipo)\b)+$",
    re.IGNORECASE,
)

_MESES_ES = (
    "",
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def redondear_moneda(valor: Decimal) -> Decimal:
    """Redondea a 2 decimales con redondeo comercial estándar (ROUND_HALF_UP)."""
    return valor.quantize(CENTAVOS, rounding=ROUND_HALF_UP)


def formatear_moneda(valor: Decimal) -> str:
    """Formatea un Decimal como moneda MXN (ej. '$18,299.99')."""
    monto = redondear_moneda(valor)
    return f"${monto:,.2f}"


def formatear_cantidad(valor: Decimal) -> str:
    """Elimina ceros decimales innecesarios en cantidades (3.00 -> '3', 2.50 -> '2.5')."""
    normalizado = valor.normalize()
    texto = format(normalizado, "f")
    return texto if texto != "-0" else "0"


def formatear_fecha_es(fecha: date, ciudad_base: str = "Orizaba, Ver.") -> str:
    """Construye la fecha formal del documento sin depender del locale de Windows."""
    mes = _MESES_ES[fecha.month]
    ciudad = ciudad_base.strip().rstrip(",")
    return f"{ciudad}, {fecha.day} de {mes} de {fecha.year}"


def generar_nombre_archivo_predeterminado(dirigido_a: str) -> str:
    """Construye el nombre por defecto 'PRESUP <DIRIGIDO A>' sin duplicar el prefijo."""
    cliente = " ".join(str(dirigido_a or "").split()).strip().upper()
    if not cliente:
        return "PRESUP"
    if cliente == "PRESUP" or cliente.startswith("PRESUP "):
        return cliente
    return f"PRESUP {cliente}"


def _extraer_objeto_respaldo(descripcion: str) -> str:
    """Obtiene una frase corta limpia cuando no coincide con el catálogo conocido."""
    limpio = _RE_MEDIDAS.sub(" ", descripcion)
    limpio = _RE_PARENTESIS.sub(" ", limpio)
    limpio = _RE_NO_LETRAS_ES.sub(" ", limpio)
    limpio = _RE_ESPACIOS.sub(" ", limpio).strip().lower()
    if not limpio:
        return ""
    palabras = limpio.split()[:3]
    frase = _RE_PALABRAS_VACIAS_FIN.sub("", " ".join(palabras)).strip()
    return frase


def _unir_en_espanol(elementos: list[str]) -> str:
    """Une elementos con comas y 'y' / 'e' natural en español."""
    if not elementos:
        return ""
    if len(elementos) == 1:
        return elementos[0]
    ultimo = elementos[-1]
    ultimo_norm = _normalizar_busqueda(ultimo)
    conjuncion = "e" if ultimo_norm.startswith(("i", "hi")) and not ultimo_norm.startswith("hie") else "y"
    if len(elementos) == 2:
        return f"{elementos[0]} {conjuncion} {ultimo}"
    return f"{', '.join(elementos[:-1])} {conjuncion} {ultimo}"


def _concordar(ms: str, fs: str, mp: str, fp: str, genero: str, plural: bool) -> str:
    """Devuelve la forma concordada de un calificador según género y número."""
    if genero == "f":
        return fp if plural else fs
    return mp if plural else ms


def _detectar_frase_objeto(desc_limpia: str) -> tuple[str, str] | None:
    """Detecta objeto base + calificadores usando expresiones precompiladas."""
    desc_norm = _normalizar_busqueda(desc_limpia)

    coincidencia = None
    for item in _OBJETOS_BASE_COMPILADOS:
        patron_re = item[0]
        if patron_re.search(desc_norm):
            coincidencia = item
            break

    if coincidencia is None:
        respaldo = _extraer_objeto_respaldo(desc_limpia)
        return (respaldo, respaldo) if respaldo else None

    _, singular, plural, genero, categoria = coincidencia
    if genero == "incontable":
        return (singular, singular)

    sing_partes = [singular]
    plur_partes = [plural]

    if categoria == "abertura":
        # 1. Calificador de apertura (corrediza, abatible, etc.)
        for patron_re, ms, fs, mp, fp in _CALIFICADORES_APERTURA_COMPILADOS:
            if patron_re.search(desc_norm):
                sing_partes.append(_concordar(ms, fs, mp, fp, genero, False))
                plur_partes.append(_concordar(ms, fs, mp, fp, genero, True))
                break

        # 2. Composición con cristal/vidrio o acabado directo
        if _RE_MENCIONA_CRISTAL.search(desc_norm):
            for patron_re, ms, _fs, _mp, _fp, en_abertura in _CALIFICADORES_CRISTAL_COMPILADOS:
                if en_abertura and patron_re.search(desc_norm):
                    sing_partes.append(f"con cristal {ms}")
                    plur_partes.append(f"con cristal {ms}")
                    break
        else:
            for patron_re, ms, fs, mp, fp, _en_abertura in _CALIFICADORES_CRISTAL_COMPILADOS:
                if ms in {"claro", "incoloro"}:
                    continue
                if patron_re.search(desc_norm):
                    sing_partes.append(_concordar(ms, fs, mp, fp, genero, False))
                    plur_partes.append(_concordar(ms, fs, mp, fp, genero, True))
                    break

    elif categoria == "cristal":
        for patron_re, ms, fs, mp, fp, _en_abertura in _CALIFICADORES_CRISTAL_COMPILADOS:
            if patron_re.search(desc_norm):
                sing_partes.append(_concordar(ms, fs, mp, fp, genero, False))
                plur_partes.append(_concordar(ms, fs, mp, fp, genero, True))
                break

    return (" ".join(sing_partes), " ".join(plur_partes))


def generar_resumen_conceptos(
    renglones: list[tuple[Decimal, str]],
    prefijo: str = "suministro e instalación de",
) -> tuple[str, list[str]]:
    """Genera un resumen breve (ej. 'suministro e instalación de ventanas y puerta')."""
    conteos: dict[tuple[str, str], Decimal] = {}
    orden: list[tuple[str, str]] = []

    for cantidad, descripcion in renglones:
        desc_limpia = (descripcion or "").strip()
        if not desc_limpia:
            continue
        frase = _detectar_frase_objeto(desc_limpia)
        if frase is None:
            continue

        if frase not in conteos:
            conteos[frase] = Decimal("0")
            orden.append(frase)
        conteos[frase] += cantidad if cantidad > 0 else Decimal("1")

    objetos_detectados: list[str] = []
    for clave in orden:
        singular, plural = clave
        objetos_detectados.append(singular if conteos[clave] <= Decimal("1") else plural)

    lista_es = _unir_en_espanol(objetos_detectados)
    prefijo_limpio = (prefijo or "").strip().rstrip(":")
    if not lista_es:
        return (prefijo_limpio or "suministro e instalación", [])
    if prefijo_limpio:
        return (f"{prefijo_limpio} {lista_es}", objetos_detectados)
    return (lista_es, objetos_detectados)


def calcular_presupuesto(
    datos: PresupuestoEntrada | PresupuestoCalculoEntrada,
    ciudad_base: str = "Orizaba, Ver.",
) -> PresupuestoCalculado:
    """Calcula importes por fila, IVA (16%), total, letras y resumen en un solo paso."""
    renglones_calculados: list[RenglonCalculado] = []
    importe_subtotal = Decimal("0.00")

    for renglon in datos.renglones:
        precio_u = redondear_moneda(renglon.precio_unitario)
        importe = redondear_moneda(renglon.cantidad * precio_u)
        iva = redondear_moneda(importe * TASA_IVA)
        total_fila = importe + iva

        importe_subtotal += importe
        renglones_calculados.append(
            RenglonCalculado(
                cantidad=renglon.cantidad,
                cantidad_texto=formatear_cantidad(renglon.cantidad),
                descripcion=renglon.descripcion,
                precio_unitario=precio_u,
                importe=importe,
                iva=iva,
                total=total_fila,
            )
        )

    importe_subtotal = redondear_moneda(importe_subtotal)
    iva_total = redondear_moneda(importe_subtotal * TASA_IVA)
    total = importe_subtotal + iva_total

    dirigido_limpio = datos.dirigido_a.strip() or "DESTINATARIO"
    nombre_archivo = datos.nombre_archivo.strip() or generar_nombre_archivo_predeterminado(
        "" if dirigido_limpio == "DESTINATARIO" else dirigido_limpio
    )
    resumen_cotizacion = datos.resumen_cotizacion.strip().rstrip(":")
    if not resumen_cotizacion:
        renglones_con_texto = [
            (r.cantidad, r.descripcion) for r in datos.renglones if r.descripcion.strip()
        ]
        if renglones_con_texto or isinstance(datos, PresupuestoEntrada):
            resumen_cotizacion, _ = generar_resumen_conceptos(
                renglones_con_texto,
                prefijo=datos.prefijo_resumen,
            )

    return PresupuestoCalculado(
        id_archivo=datos.id_archivo,
        nombre_archivo=nombre_archivo,
        fecha_iso=datos.fecha_iso,
        fecha_formateada=formatear_fecha_es(datos.fecha_iso, ciudad_base=ciudad_base),
        dirigido_a=dirigido_limpio,
        resumen_cotizacion=resumen_cotizacion,
        prefijo_resumen=datos.prefijo_resumen,
        resumen_automatico=datos.resumen_automatico,
        tamano_hoja=datos.tamano_hoja,
        renglones=renglones_calculados,
        importe_subtotal=importe_subtotal,
        iva_total=iva_total,
        total=total,
        total_formateado=formatear_moneda(total),
        total_en_letras=numero_a_letras_mxn(total),
        incluir_firma=datos.incluir_firma,
        incluir_nombre_firmante=datos.incluir_nombre_firmante,
    )


def convertir_a_cm(valor: Decimal, unidad: str) -> Decimal:
    """Convierte una medida en 'cm' o 'm' a centímetros usando Decimal."""
    if unidad == "cm":
        return valor
    if unidad == "m":
        return valor * Decimal("100")
    raise ValueError(f"Unidad no soportada: {unidad}")


def calcular_producto_rapido(
    datos: CalculoProductoRapidoEntrada,
) -> CalculoProductoRapidoSalida:
    """Calcula un renglón sugerido a partir de ancho, alto y precio base."""
    ancho_cm = convertir_a_cm(datos.ancho, datos.unidad)
    alto_cm = convertir_a_cm(datos.alto, datos.unidad)
    if ancho_cm > Decimal("2000") or alto_cm > Decimal("2000"):
        raise ValueError("Las dimensiones no pueden exceder 2000 cm (20 m).")

    area_unitaria_m2 = (ancho_cm * alto_cm) / Decimal("10000")
    factor_merma = Decimal("1") + (datos.porcentaje_merma / Decimal("100"))
    area_con_merma_m2 = area_unitaria_m2 * factor_merma

    if datos.modo_precio == "por_m2":
        precio_unitario = redondear_moneda(area_con_merma_m2 * datos.precio_base)
    else:
        precio_unitario = redondear_moneda(datos.precio_base)

    importe_estimado = redondear_moneda(precio_unitario * datos.cantidad)

    ancho_txt = formatear_cantidad(ancho_cm.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    alto_txt = formatear_cantidad(alto_cm.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    descripcion = f"{datos.tipo_producto} de {ancho_txt}cm x {alto_txt}cm"
    if datos.detalle_material:
        descripcion = f"{descripcion} ({datos.detalle_material})"

    return CalculoProductoRapidoSalida(
        ancho_cm=ancho_cm.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        alto_cm=alto_cm.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        area_unitaria_m2=area_unitaria_m2.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        area_con_merma_m2=area_con_merma_m2.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        precio_unitario_sugerido=precio_unitario,
        importe_estimado=importe_estimado,
        renglon_sugerido=RenglonEntrada(
            cantidad=datos.cantidad,
            descripcion=descripcion,
            precio_unitario=precio_unitario,
        ),
    )
