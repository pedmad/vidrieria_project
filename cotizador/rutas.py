"""Resolución unificada de rutas para desarrollo, modo portable y modo instalado."""

import ctypes
import os
import sys
from pathlib import Path

BASE_PROYECTO = Path(__file__).resolve().parent.parent


def es_ejecutable_empaquetado() -> bool:
    """Indica si la aplicación corre empaquetada con PyInstaller."""
    return bool(getattr(sys, "frozen", False))


def obtener_directorio_recursos() -> Path:
    """Devuelve la raíz donde viven los recursos estáticos empaquetados (static/)."""
    if es_ejecutable_empaquetado() and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS")).resolve()
    return BASE_PROYECTO


def obtener_directorio_static() -> Path:
    """Devuelve la ruta absoluta de la carpeta static/."""
    return obtener_directorio_recursos() / "static"


def _es_directorio_escribible(carpeta: Path) -> bool:
    """Comprueba permisos reales de escritura sin dejar archivos residuales."""
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        prueba = carpeta / f".permiso_{os.getpid()}.tmp"
        prueba.write_text("ok", encoding="utf-8")
        prueba.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def obtener_carpeta_documentos_usuario() -> Path:
    """Obtiene la carpeta real Documentos en Windows (compatible con OneDrive)."""
    if sys.platform == "win32":
        try:
            buf = ctypes.create_unicode_buffer(260)
            # CSIDL_PERSONAL = 0x0005 (Mis Documentos)
            res = ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)
            if res == 0 and buf.value:
                return Path(buf.value).resolve()
        except Exception:
            pass
    return (Path.home() / "Documents").resolve()


def obtener_carpeta_descargas_usuario() -> Path:
    """Obtiene la carpeta real Descargas (Downloads) del usuario en Windows."""
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders",
            ) as clave:
                valor, _ = winreg.QueryValueEx(
                    clave, "{374DE290-123F-4565-9164-39C4925E467B}"
                )
                if valor:
                    expandido = os.path.expandvars(str(valor))
                    return Path(expandido).resolve()
        except Exception:
            pass
    return (Path.home() / "Downloads").resolve()


def obtener_carpeta_presupuestos() -> Path:
    """Determina dónde guardar los PDFs según el modo de ejecución.

    1. Variable VIDRIERIA_PRESUPUESTOS_DIR (pruebas o configuración explícita).
    2. Código fuente / desarrollo: <raíz_proyecto>/Presupuestos.
    3. Ejecutable portable: <carpeta_del_exe>/Presupuestos (si es escribible y no instalado).
    4. Ejecutable instalado: <Documentos>/Vidriería Central/Presupuestos.
    """
    personalizada = os.environ.get("VIDRIERIA_PRESUPUESTOS_DIR", "").strip()
    if personalizada:
        return Path(personalizada).resolve()

    if not es_ejecutable_empaquetado():
        return BASE_PROYECTO / "Presupuestos"

    carpeta_exe = Path(sys.executable).resolve().parent
    marca_instalado = carpeta_exe / ".modo_instalado"
    if not marca_instalado.exists() and _es_directorio_escribible(carpeta_exe):
        return carpeta_exe / "Presupuestos"

    return obtener_carpeta_documentos_usuario() / "Vidriería Central" / "Presupuestos"


def obtener_carpeta_perfil_webview() -> Path:
    """Devuelve la carpeta persistente de datos de WebView2 (conserva localStorage)."""
    local_appdata = os.environ.get("LOCALAPPDATA", "").strip()
    if local_appdata:
        base = Path(local_appdata) / "VidrieriaCentral" / "WebView2"
    else:
        base = Path.home() / ".vidrieria_central" / "webview2"
    base.mkdir(parents=True, exist_ok=True)
    return base
