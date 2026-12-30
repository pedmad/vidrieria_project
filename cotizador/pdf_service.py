"""Generador de PDF vectorial autoajustable fiel a la plantilla de Vidriería Central."""

from functools import lru_cache
from io import BytesIO
from xml.sax.saxutils import escape

from cotizador.calculos import formatear_moneda
from cotizador.rutas import obtener_directorio_static
from cotizador.schemas import ConfiguracionHoja, PresupuestoCalculado

RUTA_FIRMA = obtener_directorio_static() / "assets" / "firma_lic_marian.png"

COLOR_BARRA_SUPERIOR = None
COLOR_BARRA_INFERIOR = None
COLOR_PANEL_FRONTAL = None
COLOR_PANEL_TRASERO = None
COLOR_REFLEJO = None
COLOR_TEXTO_OSCURO = None
COLOR_TEXTO_CONTACTO = None
COLOR_BORDE_TABLA = None
TAMANOS_HOJA = None


@lru_cache(maxsize=1)
def _cargar_reportlab():
    """Importa ReportLab bajo demanda para acelerar el arranque de la aplicación."""
    global COLOR_BARRA_SUPERIOR, COLOR_BARRA_INFERIOR, COLOR_PANEL_FRONTAL
    global COLOR_PANEL_TRASERO, COLOR_REFLEJO, COLOR_TEXTO_OSCURO
    global COLOR_TEXTO_CONTACTO, COLOR_BORDE_TABLA, TAMANOS_HOJA

    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A3, LETTER
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        Image as RLImage,
        KeepTogether,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    COLOR_BARRA_SUPERIOR = colors.HexColor("#7c8ea6")
    COLOR_BARRA_INFERIOR = colors.HexColor("#1f3864")
    COLOR_PANEL_FRONTAL = colors.HexColor("#aabfd4")
    COLOR_PANEL_TRASERO = colors.HexColor("#dde7f0")
    COLOR_REFLEJO = colors.HexColor("#c3d4e4")
    COLOR_TEXTO_OSCURO = colors.HexColor("#1b1f24")
    COLOR_TEXTO_CONTACTO = colors.HexColor("#4b5563")
    COLOR_BORDE_TABLA = colors.HexColor("#111111")
    TAMANOS_HOJA = {"carta": LETTER, "a3": A3}

    return {
        "colors": colors,
        "TA_CENTER": TA_CENTER,
        "TA_JUSTIFY": TA_JUSTIFY,
        "TA_LEFT": TA_LEFT,
        "TA_RIGHT": TA_RIGHT,
        "LETTER": LETTER,
        "ParagraphStyle": ParagraphStyle,
        "inch": inch,
        "RLImage": RLImage,
        "KeepTogether": KeepTogether,
        "Paragraph": Paragraph,
        "SimpleDocTemplate": SimpleDocTemplate,
        "Spacer": Spacer,
        "Table": Table,
        "TableStyle": TableStyle,
    }


def _dibujar_logo_vectorial(canvas, x: float, y: float, escala: float = 0.50) -> None:
    """Dibuja el logo de Vidriería Central en vector puro (sin pixelación)."""
    canvas.saveState()
    canvas.translate(x, y)
    canvas.scale(escala, escala)

    # Panel trasero de cristal (más claro)
    p_back = canvas.beginPath()
    p_back.moveTo(88, 152)
    p_back.lineTo(164, 176)
    p_back.lineTo(164, 48)
    p_back.lineTo(88, 18)
    p_back.close()
    canvas.setFillColor(COLOR_PANEL_TRASERO)
    canvas.drawPath(p_back, stroke=0, fill=1)

    # Panel delantero de cristal
    p_front = canvas.beginPath()
    p_front.moveTo(36, 142)
    p_front.lineTo(122, 176)
    p_front.lineTo(122, 42)
    p_front.lineTo(36, 6)
    p_front.close()
    canvas.setFillColor(COLOR_PANEL_FRONTAL)
    canvas.drawPath(p_front, stroke=0, fill=1)

    # Línea de brillo sutil en el borde superior izquierdo
    canvas.setStrokeColor(COLOR_REFLEJO)
    canvas.setLineWidth(1.2)
    canvas.line(36, 142, 122, 176)

    # Texto superior: VIDRIERIA
    canvas.setFillColor(COLOR_TEXTO_OSCURO)
    canvas.setFont("Helvetica", 13.5)
    canvas.drawCentredString(79, 106, "VIDRIERIA")

    # Texto principal: C E N T R A L con espaciado amplio
    t = canvas.beginText()
    t.setFont("Helvetica", 24)
    t.setFillColor(COLOR_TEXTO_OSCURO)
    t.setCharSpace(6.8)
    t.setTextOrigin(26, 77)
    t.textOut("CENTRAL")
    canvas.drawText(t)

    canvas.restoreState()


def _dibujar_iconos_contacto(canvas, x: float, y_top: float, line_step: float) -> None:
    """Dibuja los tres iconos vectoriales discretos del encabezado derecho."""
    canvas.saveState()
    canvas.setStrokeColor(COLOR_TEXTO_CONTACTO)
    canvas.setFillColor(COLOR_TEXTO_CONTACTO)
    canvas.setLineWidth(0.7)

    # Icono ubicación (pin)
    py = y_top + 1.5
    canvas.circle(x, py + 2.2, 2.3, stroke=1, fill=0)
    pin = canvas.beginPath()
    pin.moveTo(x - 1.9, py + 1.1)
    pin.lineTo(x, py - 2.6)
    pin.lineTo(x + 1.9, py + 1.1)
    canvas.drawPath(pin, stroke=1, fill=0)

    # Icono teléfono
    ty = y_top - line_step + 1.5
    canvas.circle(x, ty + 0.3, 2.7, stroke=1, fill=0)
    canvas.setLineWidth(1.0)
    canvas.line(x - 1.2, ty + 1.2, x + 1.0, ty - 0.8)

    # Icono correo (sobre)
    my = y_top - 2 * line_step + 1.2
    canvas.setLineWidth(0.7)
    canvas.rect(x - 3.0, my - 1.8, 6.0, 4.1, stroke=1, fill=0)
    canvas.line(x - 3.0, my + 2.3, x, my - 0.1)
    canvas.line(x + 3.0, my + 2.3, x, my - 0.1)

    canvas.restoreState()


def _crear_encabezado_y_pie(config: ConfiguracionHoja):
    """Devuelve el callback de ReportLab que pinta el membrete en cada página."""

    def dibujar(canvas, doc) -> None:
        width, height = doc.pagesize
        es_a3 = width > 700
        escala_logo = 0.68 if es_a3 else 0.55
        offset_logo_y = 142 if es_a3 else 118
        x_barra_inicio = 166 if es_a3 else 134
        y_barra_sup = height - (68 if es_a3 else 56)
        fuente_contacto = 9.2 if es_a3 else 7.8
        step = 13.0 if es_a3 else 11.0
        y_base = height - (30 if es_a3 else 24)
        x_texto = width - (44 if es_a3 else 38)

        canvas.saveState()

        # Logo vectorial a la izquierda
        _dibujar_logo_vectorial(canvas, 22, height - offset_logo_y, escala=escala_logo)

        # Datos de contacto arriba a la derecha
        canvas.setFillColor(COLOR_TEXTO_CONTACTO)
        canvas.setFont("Helvetica", fuente_contacto)
        canvas.drawRightString(x_texto, y_base, config.direccion)
        canvas.drawRightString(x_texto, y_base - step, config.telefonos)
        canvas.drawRightString(x_texto, y_base - 2 * step, config.correo)

        # Alinear iconos a la izquierda de la línea más larga
        ancho_max = max(
            canvas.stringWidth(config.direccion, "Helvetica", fuente_contacto),
            canvas.stringWidth(config.telefonos, "Helvetica", fuente_contacto),
            canvas.stringWidth(config.correo, "Helvetica", fuente_contacto),
        )
        _dibujar_iconos_contacto(canvas, x_texto - ancho_max - 11, y_base, step)

        # Barra horizontal azul pizarra debajo del contacto
        canvas.setFillColor(COLOR_BARRA_SUPERIOR)
        canvas.rect(x_barra_inicio, y_barra_sup, width - x_barra_inicio, 5.5 if es_a3 else 4.5, stroke=0, fill=1)

        # Barra azul marino inferior
        canvas.setFillColor(COLOR_BARRA_INFERIOR)
        canvas.rect(0, 14, width, 8.0 if es_a3 else 6.5, stroke=0, fill=1)

        canvas.restoreState()

    return dibujar


def _perfil_densidad(presupuesto: PresupuestoCalculado) -> dict[str, float]:
    """Calcula tamaños e interlineados automáticos según tamaño de hoja y conceptos."""
    cantidad = len(presupuesto.renglones)
    peso_texto = sum(len(r.descripcion) for r in presupuesto.renglones)
    puntaje = cantidad + (peso_texto / 130.0)

    if presupuesto.tamano_hoja == "a3":
        if puntaje <= 14:
            return {
                "texto_pt": 12.0,
                "interlineado_pt": 18.0,
                "tabla_pt": 11.0,
                "tabla_head_pt": 9.8,
                "pad_v": 9.0,
                "gap_bloque": 28.0,
                "gap_firma": 48.0,
                "firma_w": 155.0,
            }
        if puntaje <= 24:
            return {
                "texto_pt": 11.0,
                "interlineado_pt": 16.0,
                "tabla_pt": 10.0,
                "tabla_head_pt": 9.0,
                "pad_v": 5.5,
                "gap_bloque": 20.0,
                "gap_firma": 32.0,
                "firma_w": 140.0,
            }
        return {
            "texto_pt": 10.0,
            "interlineado_pt": 14.0,
            "tabla_pt": 9.0,
            "tabla_head_pt": 8.2,
            "pad_v": 3.8,
            "gap_bloque": 16.0,
            "gap_firma": 22.0,
            "firma_w": 125.0,
        }

    if puntaje <= 5:
        return {
            "texto_pt": 11.0,
            "interlineado_pt": 16.5,
            "tabla_pt": 10.2,
            "tabla_head_pt": 8.6,
            "pad_v": 8.0,
            "gap_bloque": 24.0,
            "gap_firma": 40.0,
            "firma_w": 136.0,
        }
    if puntaje <= 10:
        return {
            "texto_pt": 10.2,
            "interlineado_pt": 14.5,
            "tabla_pt": 9.3,
            "tabla_head_pt": 8.2,
            "pad_v": 5.0,
            "gap_bloque": 18.0,
            "gap_firma": 28.0,
            "firma_w": 122.0,
        }
    return {
        "texto_pt": 9.4,
        "interlineado_pt": 13.0,
        "tabla_pt": 8.4,
        "tabla_head_pt": 7.6,
        "pad_v": 3.4,
        "gap_bloque": 14.0,
        "gap_firma": 20.0,
        "firma_w": 110.0,
    }


def generar_pdf_bytes(
    presupuesto: PresupuestoCalculado,
    config: ConfiguracionHoja,
) -> bytes:
    """Genera el PDF completo en memoria con autoajuste de densidad y páginas."""
    rl = _cargar_reportlab()
    colors = rl["colors"]
    TA_CENTER = rl["TA_CENTER"]
    TA_JUSTIFY = rl["TA_JUSTIFY"]
    TA_LEFT = rl["TA_LEFT"]
    TA_RIGHT = rl["TA_RIGHT"]
    LETTER = rl["LETTER"]
    ParagraphStyle = rl["ParagraphStyle"]
    inch = rl["inch"]
    RLImage = rl["RLImage"]
    KeepTogether = rl["KeepTogether"]
    Paragraph = rl["Paragraph"]
    SimpleDocTemplate = rl["SimpleDocTemplate"]
    Spacer = rl["Spacer"]
    Table = rl["Table"]
    TableStyle = rl["TableStyle"]

    buffer = BytesIO()
    pagesize = TAMANOS_HOJA.get(presupuesto.tamano_hoja, LETTER)
    es_a3 = presupuesto.tamano_hoja == "a3"
    margen_x = (0.72 if es_a3 else 0.58) * inch
    doc = SimpleDocTemplate(
        buffer,
        pagesize=pagesize,
        leftMargin=margen_x,
        rightMargin=margen_x,
        topMargin=(1.78 if es_a3 else 1.50) * inch,
        bottomMargin=(0.68 if es_a3 else 0.60) * inch,
        title=presupuesto.nombre_archivo,
        author=config.nombre_negocio,
    )

    dens = _perfil_densidad(presupuesto)
    ancho_util = pagesize[0] - (2 * margen_x)

    estilo_fecha = ParagraphStyle(
        "fecha",
        fontName="Helvetica",
        fontSize=dens["texto_pt"] + 0.5,
        leading=dens["interlineado_pt"],
        alignment=TA_RIGHT,
        textColor=COLOR_TEXTO_OSCURO,
    )
    estilo_destinatario = ParagraphStyle(
        "destinatario",
        fontName="Helvetica",
        fontSize=dens["texto_pt"],
        leading=dens["interlineado_pt"] - 1.5,
        alignment=TA_LEFT,
        textColor=COLOR_TEXTO_OSCURO,
    )
    estilo_intro = ParagraphStyle(
        "intro",
        fontName="Helvetica",
        fontSize=dens["texto_pt"],
        leading=dens["interlineado_pt"],
        alignment=TA_JUSTIFY,
        textColor=COLOR_TEXTO_OSCURO,
    )
    estilo_cierre = ParagraphStyle(
        "cierre",
        fontName="Helvetica",
        fontSize=dens["texto_pt"],
        leading=dens["interlineado_pt"],
        alignment=TA_JUSTIFY,
        firstLineIndent=36,
        textColor=COLOR_TEXTO_OSCURO,
    )
    estilo_firmante = ParagraphStyle(
        "firmante",
        fontName="Helvetica",
        fontSize=9.2,
        leading=12,
        alignment=TA_CENTER,
        textColor=COLOR_TEXTO_OSCURO,
    )
    estilo_th = ParagraphStyle(
        "th",
        fontName="Helvetica-Bold",
        fontSize=dens["tabla_head_pt"],
        leading=dens["tabla_head_pt"] + 2,
        alignment=TA_CENTER,
        textColor=COLOR_TEXTO_OSCURO,
    )
    estilo_td_centro = ParagraphStyle(
        "td_centro",
        fontName="Helvetica",
        fontSize=dens["tabla_pt"],
        leading=dens["tabla_pt"] + 2.8,
        alignment=TA_CENTER,
        textColor=COLOR_TEXTO_OSCURO,
    )
    estilo_td_izq = ParagraphStyle(
        "td_izq",
        fontName="Helvetica",
        fontSize=dens["tabla_pt"],
        leading=dens["tabla_pt"] + 2.8,
        alignment=TA_LEFT,
        textColor=COLOR_TEXTO_OSCURO,
    )
    estilo_td_der = ParagraphStyle(
        "td_der",
        fontName="Helvetica",
        fontSize=dens["tabla_pt"],
        leading=dens["tabla_pt"] + 2.8,
        alignment=TA_RIGHT,
        textColor=COLOR_TEXTO_OSCURO,
    )
    estilo_td_bold_der = ParagraphStyle(
        "td_bold_der",
        fontName="Helvetica-Bold",
        fontSize=dens["tabla_pt"],
        leading=dens["tabla_pt"] + 2.8,
        alignment=TA_RIGHT,
        textColor=COLOR_TEXTO_OSCURO,
    )

    elementos = []

    # Fecha alineada a la derecha
    elementos.append(Paragraph(escape(presupuesto.fecha_formateada), estilo_fecha))
    elementos.append(Spacer(1, dens["gap_bloque"] + 8))

    # Destinatario + PRESENTE:
    elementos.append(
        Paragraph(
            f"{escape(presupuesto.dirigido_a.upper())}<br/>PRESENTE:",
            estilo_destinatario,
        )
    )
    elementos.append(Spacer(1, max(12, dens["gap_bloque"] - 6)))

    # Párrafo introductorio fijo + resumen editable
    intro_texto = (
        f"{escape(config.frase_inicial_fija)} "
        f"{escape(presupuesto.resumen_cotizacion)}:"
    )
    elementos.append(Paragraph(intro_texto, estilo_intro))
    elementos.append(Spacer(1, max(10, dens["gap_bloque"] - 10)))

    # Tabla de 6 columnas idéntica al PDF real
    filas = [
        [
            Paragraph("CANTIDAD", estilo_th),
            Paragraph("DESCRIPCION", estilo_th),
            Paragraph("P. UNITARIO", estilo_th),
            Paragraph("IMPORTE", estilo_th),
            Paragraph("IVA", estilo_th),
            Paragraph("TOTAL", estilo_th),
        ]
    ]

    for renglon in presupuesto.renglones:
        filas.append(
            [
                Paragraph(escape(renglon.cantidad_texto), estilo_td_centro),
                Paragraph(escape(renglon.descripcion).replace("\n", "<br/>"), estilo_td_izq),
                Paragraph(formatear_moneda(renglon.precio_unitario), estilo_td_der),
                Paragraph(formatear_moneda(renglon.importe), estilo_td_der),
                Paragraph(formatear_moneda(renglon.iva), estilo_td_der),
                Paragraph(formatear_moneda(renglon.total), estilo_td_der),
            ]
        )

    tiene_fila_resumen = len(presupuesto.renglones) >= 2
    if tiene_fila_resumen:
        filas.append(
            [
                Paragraph("", estilo_td_centro),
                Paragraph("TOTAL", estilo_td_bold_der),
                Paragraph("", estilo_td_centro),
                Paragraph(formatear_moneda(presupuesto.importe_subtotal), estilo_td_bold_der),
                Paragraph(formatear_moneda(presupuesto.iva_total), estilo_td_bold_der),
                Paragraph(formatear_moneda(presupuesto.total), estilo_td_bold_der),
            ]
        )

    # Proporciones de columna: suman 100% del ancho útil (evita cortes en 'CANTIDAD' y '$18,300.00')
    anchos_col = [
        ancho_util * 0.115,  # CANTIDAD
        ancho_util * 0.380,  # DESCRIPCION
        ancho_util * 0.130,  # P. UNITARIO
        ancho_util * 0.130,  # IMPORTE
        ancho_util * 0.110,  # IVA
        ancho_util * 0.135,  # TOTAL
    ]

    tabla = Table(filas, colWidths=anchos_col, repeatRows=1)
    estilos_tabla = [
        ("BOX", (0, 0), (-1, -1), 1.35, COLOR_BORDE_TABLA),
        ("INNERGRID", (0, 0), (-1, -1), 0.75, COLOR_BORDE_TABLA),
        ("LINEBELOW", (0, 0), (-1, 0), 1.1, COLOR_BORDE_TABLA),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("TOPPADDING", (0, 1), (-1, -1), dens["pad_v"]),
        ("BOTTOMPADDING", (0, 1), (-1, -1), dens["pad_v"]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    if tiene_fila_resumen:
        estilos_tabla.append(("LINEABOVE", (0, -1), (-1, -1), 1.15, COLOR_BORDE_TABLA))
        estilos_tabla.append(("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#f4f6f9")))

    tabla.setStyle(TableStyle(estilos_tabla))
    elementos.append(tabla)

    # Párrafo legal de cierre + firma juntos para evitar que la firma quede huérfana
    bloque_cierre = [Spacer(1, dens["gap_bloque"] + 4)]
    cierre_html = (
        f"La presente cotización importa la cantidad de &nbsp;"
        f"{escape(presupuesto.total_formateado)} &nbsp;&nbsp;"
        f"({escape(presupuesto.total_en_letras)}) &nbsp;"
        f"{escape(config.nota_condiciones)}"
    )
    bloque_cierre.append(Paragraph(cierre_html, estilo_cierre))

    if presupuesto.incluir_firma or presupuesto.incluir_nombre_firmante:
        bloque_cierre.append(Spacer(1, dens["gap_firma"]))
        if presupuesto.incluir_firma and RUTA_FIRMA.exists():
            # Mantener proporción natural de la firma (609x484)
            firma_w = dens["firma_w"]
            firma_h = firma_w * (484.0 / 609.0)
            img_firma = RLImage(str(RUTA_FIRMA), width=firma_w, height=firma_h)
            img_firma.hAlign = "CENTER"
            bloque_cierre.append(img_firma)
            bloque_cierre.append(Spacer(1, 4))
        if presupuesto.incluir_nombre_firmante:
            bloque_cierre.append(
                Paragraph(escape(config.nombre_firmante.upper()), estilo_firmante)
            )

    elementos.append(KeepTogether(bloque_cierre))

    callback = _crear_encabezado_y_pie(config)
    doc.build(elementos, onFirstPage=callback, onLaterPages=callback)
    return buffer.getvalue()
