"""Gestión directa de archivos PDF y JSON en carpetas por mes (Presupuestos/)."""

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from cotizador.rutas import (
    obtener_carpeta_descargas_usuario,
    obtener_carpeta_presupuestos,
)
from cotizador.schemas import (
    ConfiguracionHoja,
    PresupuestoCalculado,
    ResumenArchivoGuardado,
)

BASE_DIR = Path(__file__).resolve().parent.parent
_CARPETA_PRESUPUESTOS_INICIAL = obtener_carpeta_presupuestos()
CARPETA_PRESUPUESTOS = _CARPETA_PRESUPUESTOS_INICIAL
ARCHIVO_CONFIG = CARPETA_PRESUPUESTOS / ".configuracion_hoja.json"

_CARACTERES_INVALIDOS_WIN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RE_ESPACIOS = re.compile(r"\s+")
_PATRON_FECHA_INICIO = re.compile(r"^(\d{4}-\d{2}-\d{2})\s*-\s*(.+)$")

_CACHE_CONFIG: tuple[str, int, ConfiguracionHoja] | None = None


def _carpeta_activa() -> Path:
    """Devuelve la carpeta activa de presupuestos respetando variables y parches."""
    if CARPETA_PRESUPUESTOS != _CARPETA_PRESUPUESTOS_INICIAL:
        return CARPETA_PRESUPUESTOS
    return obtener_carpeta_presupuestos()


def _archivo_config_activo() -> Path:
    """Ubicación del archivo .configuracion_hoja.json de la carpeta activa."""
    return _carpeta_activa() / ".configuracion_hoja.json"


def asegurar_carpeta_base() -> Path:
    """Crea la carpeta Presupuestos/ si todavía no existe."""
    carpeta = _carpeta_activa()
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def sanitizar_nombre_archivo(nombre: str) -> str:
    """Limpia un nombre para que sea seguro y válido en Windows."""
    limpio = _CARACTERES_INVALIDOS_WIN.sub(" ", nombre)
    limpio = _RE_ESPACIOS.sub(" ", limpio).strip(" .")
    if limpio.lower().endswith(".pdf"):
        limpio = limpio[:-4].strip(" .")
    return (limpio or "Presupuesto")[:120]


def _resolver_ruta_segura(id_archivo: str) -> Path:
    """Resuelve una ruta relativa validando que no salga de Presupuestos/."""
    base = asegurar_carpeta_base().resolve()
    normalizado = id_archivo.replace("\\", "/").lstrip("/")
    if not normalizado or ".." in Path(normalizado).parts:
        raise ValueError("Ruta de archivo no válida.")
    candidato = (base / normalizado).resolve()
    if not candidato.is_relative_to(base):
        raise ValueError("Ruta fuera de la carpeta de presupuestos.")
    return candidato


def _ruta_json_de_pdf(ruta_pdf: Path) -> Path:
    """Devuelve la ubicación interna del JSON asociado dentro de .datos/."""
    return ruta_pdf.parent / ".datos" / f"{ruta_pdf.stem}.json"


def _ruta_unica(carpeta: Path, nombre_stem: str, extension: str, ignorar: Path | None = None) -> Path:
    """Evita sobrescribir otro archivo diferente agregando un sufijo numérico."""
    candidato = carpeta / f"{nombre_stem}{extension}"
    contador = 2
    while candidato.exists() and (ignorar is None or candidato.resolve() != ignorar.resolve()):
        candidato = carpeta / f"{nombre_stem} ({contador}){extension}"
        contador += 1
    return candidato


def _clientes_desde_archivos_existentes() -> list[str]:
    """Recupera destinatarios previos cuando todavía no existe la lista guardada."""
    base = asegurar_carpeta_base().resolve()
    vistos: set[str] = set()
    clientes: list[str] = []
    for ruta in base.rglob("*.json"):
        if ruta.name == ".configuracion_hoja.json" or ruta.parent.name != ".datos":
            continue
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            cliente = " ".join(str(datos.get("dirigido_a") or "").split()).strip()
        except (OSError, json.JSONDecodeError, ValueError):
            continue
        clave = cliente.casefold()
        if cliente and clave != "sin especificar" and clave not in vistos:
            vistos.add(clave)
            clientes.append(cliente)
    clientes.sort(key=str.casefold)
    return clientes


def cargar_configuracion_hoja() -> ConfiguracionHoja:
    """Lee la configuración de la hoja con caché en memoria validado por mtime."""
    global _CACHE_CONFIG
    asegurar_carpeta_base()
    archivo_cfg = _archivo_config_activo()
    clave_ruta = str(archivo_cfg.resolve())

    if archivo_cfg.exists():
        mtime_ns = archivo_cfg.stat().st_mtime_ns
        if _CACHE_CONFIG and _CACHE_CONFIG[0] == clave_ruta and _CACHE_CONFIG[1] == mtime_ns:
            return _CACHE_CONFIG[2].model_copy(deep=True)

        datos = json.loads(archivo_cfg.read_text(encoding="utf-8"))
        config = ConfiguracionHoja.model_validate(datos)
        if not config.clientes_frecuentes and "clientes_frecuentes" not in datos:
            recuperados = _clientes_desde_archivos_existentes()
            if recuperados:
                config.clientes_frecuentes = recuperados
                return guardar_configuracion_hoja(config)

        _CACHE_CONFIG = (clave_ruta, mtime_ns, config)
        return config.model_copy(deep=True)

    config = ConfiguracionHoja(clientes_frecuentes=_clientes_desde_archivos_existentes())
    return guardar_configuracion_hoja(config)


def registrar_cliente_frecuente(dirigido_a: str) -> ConfiguracionHoja:
    """Agrega automáticamente un cliente nuevo a la lista frecuente sin duplicarlo."""
    config = cargar_configuracion_hoja()
    cliente = " ".join(str(dirigido_a or "").split()).strip()
    if not cliente or cliente.casefold() in {"sin especificar", "destinatario"}:
        return config
    if any(existente.casefold() == cliente.casefold() for existente in config.clientes_frecuentes):
        return config
    config.clientes_frecuentes.append(cliente)
    config.clientes_frecuentes.sort(key=str.casefold)
    return guardar_configuracion_hoja(config)


def guardar_configuracion_hoja(config: ConfiguracionHoja) -> ConfiguracionHoja:
    """Persiste la configuración fija del membrete y actualiza el caché en memoria."""
    global _CACHE_CONFIG
    asegurar_carpeta_base()
    archivo_cfg = _archivo_config_activo()
    archivo_cfg.write_text(
        json.dumps(config.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    mtime_ns = archivo_cfg.stat().st_mtime_ns
    _CACHE_CONFIG = (str(archivo_cfg.resolve()), mtime_ns, config.model_copy(deep=True))
    return config


def guardar_presupuesto(
    presupuesto: PresupuestoCalculado,
    pdf_bytes: bytes,
) -> ResumenArchivoGuardado:
    """Guarda el PDF visible en Presupuestos/AAAA-MM/ y su JSON interno en .datos/."""
    base = asegurar_carpeta_base().resolve()
    mes_clave = presupuesto.fecha_iso.strftime("%Y-%m")
    carpeta_mes = base / mes_clave
    carpeta_datos = carpeta_mes / ".datos"
    carpeta_mes.mkdir(parents=True, exist_ok=True)
    carpeta_datos.mkdir(parents=True, exist_ok=True)

    nombre_limpio = sanitizar_nombre_archivo(presupuesto.nombre_archivo)
    # Evitar duplicar el prefijo de fecha si el usuario ya lo escribió
    coincidencia = _PATRON_FECHA_INICIO.match(nombre_limpio)
    if coincidencia:
        nombre_limpio = sanitizar_nombre_archivo(coincidencia.group(2))
    stem = f"{presupuesto.fecha_iso.isoformat()} - {nombre_limpio}"

    ruta_anterior: Path | None = None
    json_anterior: Path | None = None
    if presupuesto.id_archivo:
        try:
            candidato = _resolver_ruta_segura(presupuesto.id_archivo)
            if candidato.exists() and candidato.suffix.lower() == ".pdf":
                ruta_anterior = candidato
                json_anterior = _ruta_json_de_pdf(candidato)
        except ValueError:
            ruta_anterior = None

    ruta_pdf = _ruta_unica(carpeta_mes, stem, ".pdf", ignorar=ruta_anterior)
    ruta_json = _ruta_json_de_pdf(ruta_pdf)

    # Actualizar datos guardados con el nombre final asignado en disco
    datos_json = presupuesto.model_dump(mode="json")
    id_nuevo = ruta_pdf.resolve().relative_to(base).as_posix()
    datos_json["id_archivo"] = id_nuevo
    datos_json["nombre_archivo"] = nombre_limpio

    ruta_pdf.write_bytes(pdf_bytes)
    ruta_json.write_text(
        json.dumps(datos_json, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Si se estaba editando un presupuesto y cambió fecha o nombre, limpiar copia previa
    if ruta_anterior and ruta_anterior.resolve() != ruta_pdf.resolve():
        ruta_anterior.unlink(missing_ok=True)
        if json_anterior and json_anterior.exists():
            json_anterior.unlink(missing_ok=True)

    # Recordar automáticamente este cliente en la lista de 'Dirigido a'
    registrar_cliente_frecuente(presupuesto.dirigido_a)

    return _construir_resumen(ruta_pdf)


def _construir_resumen(ruta_pdf: Path) -> ResumenArchivoGuardado:
    """Arma el resumen de un PDF real en disco usando su JSON interno si existe."""
    base = asegurar_carpeta_base().resolve()
    rel = ruta_pdf.resolve().relative_to(base).as_posix()
    carpeta = ruta_pdf.parent.relative_to(base).as_posix()
    if carpeta == ".":
        carpeta = "Raíz"

    ruta_json = _ruta_json_de_pdf(ruta_pdf)
    stat = ruta_pdf.stat()

    fecha_fallback = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d")
    match_fecha = _PATRON_FECHA_INICIO.match(ruta_pdf.stem)
    if match_fecha:
        fecha_iso = match_fecha.group(1)
        nombre_sin_ext = match_fecha.group(2)
    else:
        fecha_iso = fecha_fallback
        nombre_sin_ext = ruta_pdf.stem

    mes_clave = fecha_iso[:7]
    dirigido_a = "Sin especificar"
    resumen = ""
    total_str: str | None = None
    total_num: float | None = None
    cant_renglones: int | None = None
    editable = False

    if ruta_json.exists():
        try:
            meta = json.loads(ruta_json.read_text(encoding="utf-8"))
            fecha_iso = str(meta.get("fecha_iso", fecha_iso))
            mes_clave = fecha_iso[:7]
            dirigido_a = str(meta.get("dirigido_a", dirigido_a))
            resumen = str(meta.get("resumen_cotizacion", ""))
            total_str = meta.get("total_formateado")
            total_raw = meta.get("total")
            total_num = float(total_raw) if total_raw is not None else None
            renglones = meta.get("renglones")
            cant_renglones = len(renglones) if isinstance(renglones, list) else None
            nombre_sin_ext = str(meta.get("nombre_archivo") or nombre_sin_ext)
            editable = True
        except (OSError, json.JSONDecodeError, ValueError):
            editable = False

    return ResumenArchivoGuardado(
        id_archivo=rel,
        carpeta=carpeta,
        nombre_pdf=ruta_pdf.name,
        nombre_sin_extension=nombre_sin_ext,
        fecha_iso=fecha_iso,
        mes_clave=mes_clave,
        dirigido_a=dirigido_a,
        resumen_cotizacion=resumen,
        total=total_str,
        total_numero=total_num,
        cantidad_renglones=cant_renglones,
        editable=editable,
        tamano_bytes=stat.st_size,
        url_pdf=f"/api/presupuestos/archivo?id={quote(rel, safe='')}",
    )


def listar_presupuestos() -> list[ResumenArchivoGuardado]:
    """Escanea directamente todos los PDFs reales dentro de Presupuestos/."""
    base = asegurar_carpeta_base().resolve()
    archivos: list[ResumenArchivoGuardado] = []

    for ruta in base.rglob("*.pdf"):
        # Ignorar cualquier cosa dentro de subcarpetas ocultas (como .datos)
        if any(parte.startswith(".") for parte in ruta.relative_to(base).parts[:-1]):
            continue
        if ruta.is_file():
            archivos.append(_construir_resumen(ruta))

    archivos.sort(key=lambda item: (item.fecha_iso, item.nombre_pdf.lower()), reverse=True)
    return archivos


def obtener_ruta_pdf(id_archivo: str) -> Path:
    """Devuelve la ruta absoluta de un PDF existente tras validarla."""
    ruta = _resolver_ruta_segura(id_archivo)
    if not ruta.exists() or ruta.suffix.lower() != ".pdf":
        raise FileNotFoundError("No se encontró el archivo PDF solicitado.")
    return ruta


def obtener_detalle_presupuesto(id_archivo: str) -> dict:
    """Carga el JSON editable asociado a un presupuesto guardado."""
    ruta_pdf = obtener_ruta_pdf(id_archivo)
    ruta_json = _ruta_json_de_pdf(ruta_pdf)
    if not ruta_json.exists():
        raise FileNotFoundError("Este PDF fue agregado manualmente y no tiene datos editables.")
    datos = json.loads(ruta_json.read_text(encoding="utf-8"))
    datos["id_archivo"] = id_archivo.replace("\\", "/").lstrip("/")
    return datos


def renombrar_presupuesto(id_archivo: str, nuevo_nombre: str) -> ResumenArchivoGuardado:
    """Cambia el nombre real del PDF (y su JSON asociado) manteniendo la fecha."""
    ruta_actual = obtener_ruta_pdf(id_archivo)
    json_actual = _ruta_json_de_pdf(ruta_actual)

    nombre_limpio = sanitizar_nombre_archivo(nuevo_nombre)
    match_nuevo = _PATRON_FECHA_INICIO.match(nombre_limpio)
    if match_nuevo:
        nombre_limpio = sanitizar_nombre_archivo(match_nuevo.group(2))

    # Conservar el prefijo de fecha si el archivo ya lo tenía
    match_actual = _PATRON_FECHA_INICIO.match(ruta_actual.stem)
    if match_actual:
        nuevo_stem = f"{match_actual.group(1)} - {nombre_limpio}"
    else:
        nuevo_stem = nombre_limpio

    ruta_nueva = _ruta_unica(ruta_actual.parent, nuevo_stem, ".pdf", ignorar=ruta_actual)
    ruta_actual.rename(ruta_nueva)

    if json_actual.exists():
        base = asegurar_carpeta_base().resolve()
        json_nuevo = _ruta_json_de_pdf(ruta_nueva)
        json_nuevo.parent.mkdir(parents=True, exist_ok=True)
        datos = json.loads(json_actual.read_text(encoding="utf-8"))
        id_nuevo = ruta_nueva.resolve().relative_to(base).as_posix()
        datos["id_archivo"] = id_nuevo
        datos["nombre_archivo"] = nombre_limpio
        json_nuevo.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
        if json_actual.resolve() != json_nuevo.resolve():
            json_actual.unlink(missing_ok=True)

    return _construir_resumen(ruta_nueva)


def eliminar_presupuesto(id_archivo: str) -> None:
    """Elimina un PDF y su JSON interno asociado de la carpeta Presupuestos/."""
    ruta_pdf = obtener_ruta_pdf(id_archivo)
    ruta_json = _ruta_json_de_pdf(ruta_pdf)
    ruta_pdf.unlink(missing_ok=True)
    if ruta_json.exists():
        ruta_json.unlink(missing_ok=True)


def copiar_pdf_a_descargas(id_archivo: str) -> str:
    """Copia el PDF guardado a la carpeta Descargas del usuario sin regenerarlo."""
    ruta_pdf = obtener_ruta_pdf(id_archivo)
    carpeta_descargas = obtener_carpeta_descargas_usuario()
    carpeta_descargas.mkdir(parents=True, exist_ok=True)
    destino = carpeta_descargas / ruta_pdf.name
    shutil.copy2(ruta_pdf, destino)
    return str(destino)


def abrir_archivo_pdf_en_sistema(id_archivo: str) -> str:
    """Abre un PDF guardado con el visor predeterminado del sistema operativo."""
    ruta_pdf = obtener_ruta_pdf(id_archivo)
    if sys.platform == "win32" and hasattr(os, "startfile"):
        os.startfile(str(ruta_pdf))  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", str(ruta_pdf)])
    return str(ruta_pdf)


def abrir_carpeta_en_explorador(carpeta: str | None = None) -> str:
    """Abre la carpeta de presupuestos (o una subcarpeta mensual) en Windows."""
    base = asegurar_carpeta_base().resolve()
    if carpeta and carpeta != "Raíz":
        destino = _resolver_ruta_segura(carpeta)
        if not destino.exists() or not destino.is_dir():
            destino = base
    else:
        destino = base
    subprocess.Popen(["explorer.exe", str(destino)])
    return str(destino)
