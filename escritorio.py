"""Aplicación de escritorio basada en Chromium (WebView2) para Vidriería Central."""

from __future__ import annotations

import ctypes
import json
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.request import Request, urlopen

# En ejecutables Windows sin consola (--noconsole), stdout y stderr son None
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from cotizador.rutas import obtener_carpeta_perfil_webview, obtener_directorio_static

if TYPE_CHECKING:
    import uvicorn
    import webview

TITULO_VENTANA = "Vidriería Central — Presupuestos"
APP_USER_MODEL_ID = "VidrieriaCentral.Presupuestos.App"
_MUTEX_UNICIDAD = None
_ICONO_WINFORMS_REF = None

_HTML_CARGA_INICIAL = (
    "<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'>"
    "<style>"
    "html,body{margin:0;height:100%;background:#f3f2f1;color:#201f1e;"
    "font-family:'Segoe UI',system-ui,sans-serif;display:flex;"
    "align-items:center;justify-content:center;overflow:hidden}"
    ".caja{text-align:center}"
    ".punto{width:28px;height:28px;margin:0 auto 12px;border:3px solid #d1d1d1;"
    "border-top-color:#0078d4;border-radius:50%;animation:g .7s linear infinite}"
    "@keyframes g{to{transform:rotate(360deg)}}"
    ".t{font-size:15px;font-weight:600;margin:0}"
    ".s{font-size:12px;color:#605e5c;margin:4px 0 0}"
    "</style></head><body><div class='caja'>"
    "<div class='punto'></div>"
    "<p class='t'>Vidriería Central</p>"
    "<p class='s'>Abriendo presupuestos...</p>"
    "</div></body></html>"
)

_CODIGOS_REDIMENSION_WIN32: dict[str, int] = {
    "w": 10,   # HTLEFT
    "e": 11,   # HTRIGHT
    "n": 12,   # HTTOP
    "nw": 13,  # HTTOPLEFT
    "ne": 14,  # HTTOPRIGHT
    "s": 15,   # HTBOTTOM
    "sw": 16,  # HTBOTTOMLEFT
    "se": 17,  # HTBOTTOMRIGHT
}


def _verificar_instancia_unica() -> bool:
    """Evita abrir múltiples ventanas duplicadas y enfoca la existente en Windows."""
    global _MUTEX_UNICIDAD
    if sys.platform != "win32":
        return True

    kernel32 = ctypes.windll.kernel32
    user32 = ctypes.windll.user32
    _MUTEX_UNICIDAD = kernel32.CreateMutexW(
        None, False, "Local\\VidrieriaCentralPresupuestos_Mutex_v1"
    )
    # ERROR_ALREADY_EXISTS = 183
    if kernel32.GetLastError() == 183:
        for titulo in (TITULO_VENTANA, f"● {TITULO_VENTANA}"):
            hwnd = user32.FindWindowW(None, titulo)
            if hwnd:
                # SW_RESTORE = 9
                if user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, 9)
                user32.SetForegroundWindow(hwnd)
                break
        return False
    return True


def _obtener_puerto_libre() -> int:
    """Obtiene un puerto local libre en 127.0.0.1 sin conflictos."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _esperar_servidor(puerto: int, timeout_seg: float = 12.0) -> bool:
    """Espera hasta que el servidor FastAPI acepte conexiones locales."""
    inicio = time.monotonic()
    while (time.monotonic() - inicio) < timeout_seg:
        try:
            with socket.create_connection(("127.0.0.1", puerto), timeout=0.15):
                return True
        except OSError:
            time.sleep(0.015)
    return False


def _ajustar_area_maximizada_winforms(form) -> None:
    """Ajusta MaximizedBounds para respetar la barra de tareas en ventanas sin marco."""
    try:
        import System.Windows.Forms as WinForms
        from System.Drawing import Rectangle

        pantalla = WinForms.Screen.FromControl(form)
        area = pantalla.WorkingArea
        limites = pantalla.Bounds
        form.MaximizedBounds = Rectangle(
            area.X - limites.X,
            area.Y - limites.Y,
            area.Width,
            area.Height,
        )
    except Exception:
        pass


def _configurar_identidad_barra_tareas() -> None:
    """Asigna un AppUserModelID propio para mostrar el ícono oficial en la barra de tareas."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass


def _aplicar_icono_ventana_winforms(form, ruta_icono: Path | None) -> None:
    """Asigna el ícono oficial .ico tanto a WinForms como a Win32 (barra de tareas y Alt+Tab)."""
    global _ICONO_WINFORMS_REF
    if ruta_icono is None or not ruta_icono.exists():
        return
    try:
        from System.Drawing import Icon as NetIcon

        icono = NetIcon(str(ruta_icono))
        _ICONO_WINFORMS_REF = icono
        form.ShowIcon = True
        form.ShowInTaskbar = True
        form.Icon = icono
        if sys.platform == "win32":
            hwnd = int(form.Handle.ToInt64())
            handle_icono = int(icono.Handle.ToInt64())
            # WM_SETICON = 0x0080, ICON_SMALL = 0, ICON_BIG = 1
            ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 0, handle_icono)
            ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 1, handle_icono)
    except Exception:
        pass


def _guardar_pdf_temporal_compartir(datos_presupuesto: dict) -> Path:
    """Genera el PDF actualizado con su nombre limpio en una carpeta temporal dedicada."""
    from cotizador import almacenamiento
    from cotizador.calculos import calcular_presupuesto
    from cotizador.pdf_service import generar_pdf_bytes
    from cotizador.schemas import PresupuestoEntrada

    carpeta_temp = Path(tempfile.gettempdir()) / "VidrieriaCentral_Compartir"
    carpeta_temp.mkdir(parents=True, exist_ok=True)

    # Limpiar archivos antiguos para no acumular copias temporales (máx. 20)
    existentes = sorted(
        (p for p in carpeta_temp.glob("*.pdf") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for viejo in existentes[20:]:
        try:
            viejo.unlink(missing_ok=True)
        except OSError:
            pass

    config = almacenamiento.cargar_configuracion_hoja()
    entrada = PresupuestoEntrada.model_validate(datos_presupuesto)
    calculado = calcular_presupuesto(entrada, ciudad_base=config.ciudad_base)
    pdf_bytes = generar_pdf_bytes(calculado, config)
    nombre_seguro = almacenamiento.sanitizar_nombre_archivo(calculado.nombre_archivo)
    ruta_pdf = carpeta_temp / f"{calculado.fecha_iso.isoformat()} - {nombre_seguro}.pdf"
    ruta_pdf.write_bytes(pdf_bytes)
    return ruta_pdf


def _colocar_archivo_y_texto_en_portapapeles(ruta_pdf: Path, texto: str) -> bool:
    """Coloca un archivo PDF (FileDrop) y texto (UnicodeText) a la vez en el portapapeles."""
    import System.Windows.Forms as WinForms
    from System.Collections.Specialized import StringCollection

    archivos = StringCollection()
    archivos.Add(str(ruta_pdf.resolve()))

    paquete = WinForms.DataObject()
    paquete.SetFileDropList(archivos)
    if texto:
        paquete.SetData(WinForms.DataFormats.UnicodeText, True, str(texto))
        paquete.SetData(WinForms.DataFormats.Text, True, str(texto))
    WinForms.Clipboard.SetDataObject(paquete, True)
    return True


def _aplicar_esquinas_redondeadas_win11(hwnd: int) -> None:
    """Activa esquinas redondeadas y sombra nativa DWM en Windows 11."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        # DWMWA_WINDOW_CORNER_PREFERENCE = 33, DWMWCP_ROUND = 2
        preferencia = ctypes.c_int(2)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, 33, ctypes.byref(preferencia), ctypes.sizeof(preferencia)
        )
    except Exception:
        pass


class _ControladorServidor:
    """Mantiene la referencia al servidor FastAPI arrancado en paralelo."""

    def __init__(self, servidor: uvicorn.Server) -> None:
        self.servidor = servidor
        self.error: str | None = None

    def iniciar(self) -> None:
        try:
            self.servidor.run()
        except Exception as exc:
            self.error = str(exc)

    def detener(self) -> None:
        self.servidor.should_exit = True


class PuenteVentanaEscritorio:
    """API nativa expuesta a JavaScript mediante window.pywebview.api."""

    def __init__(self, controlador: _ControladorServidor) -> None:
        self._ventana: webview.Window | None = None
        self._controlador = controlador

    def vincular_ventana(self, ventana: webview.Window) -> None:
        self._ventana = ventana

    def minimizar_ventana(self) -> None:
        if self._ventana is not None:
            self._ventana.minimize()

    def esta_maximizada(self) -> bool:
        if self._ventana is None or getattr(self._ventana, "native", None) is None:
            return False
        try:
            import System.Windows.Forms as WinForms

            return bool(
                self._ventana.native.WindowState == WinForms.FormWindowState.Maximized
            )
        except Exception:
            return False

    def alternar_maximizar_ventana(self) -> bool:
        if self._ventana is None:
            return False
        form = getattr(self._ventana, "native", None)
        if form is not None:
            _ajustar_area_maximizada_winforms(form)
        if self.esta_maximizada():
            self._ventana.restore()
            return False
        self._ventana.maximize()
        return True

    def iniciar_arrastre_ventana(self) -> None:
        """Delega el arrastre de la barra personalizada al gestor nativo de Windows."""
        self._enviar_mensaje_ncl(2)  # HTCAPTION = 2

    def iniciar_redimension_ventana(self, direccion: str) -> None:
        """Permite redimensionar bordes y esquinas de forma nativa en Windows."""
        codigo = _CODIGOS_REDIMENSION_WIN32.get(str(direccion or "").lower())
        if codigo is not None and not self.esta_maximizada():
            self._enviar_mensaje_ncl(codigo)

    def _enviar_mensaje_ncl(self, ht_codigo: int) -> None:
        if sys.platform != "win32" or self._ventana is None:
            return
        form = getattr(self._ventana, "native", None)
        if form is None:
            return
        try:
            from System import Action

            def _ejecutar_en_ui() -> None:
                hwnd = int(form.Handle.ToInt64())
                ctypes.windll.user32.ReleaseCapture()
                # WM_NCLBUTTONDOWN = 0x00A1
                ctypes.windll.user32.SendMessageW(hwnd, 0x00A1, ht_codigo, 0)

            if form.InvokeRequired:
                form.BeginInvoke(Action(_ejecutar_en_ui))
            else:
                _ejecutar_en_ui()
        except Exception:
            pass

    def cerrar_ventana(self) -> None:
        self._controlador.detener()
        if self._ventana is not None:
            self._ventana.destroy()

    def copiar_a_descargas(self, id_archivo: str) -> str:
        """Copia el PDF recién guardado a la carpeta Descargas del usuario."""
        from cotizador import almacenamiento

        return almacenamiento.copiar_pdf_a_descargas(id_archivo)

    def abrir_pdf_sistema(self, id_archivo: str) -> str:
        """Abre un presupuesto guardado con el lector PDF predeterminado de Windows."""
        from cotizador import almacenamiento

        return almacenamiento.abrir_archivo_pdf_en_sistema(id_archivo)

    def copiar_portapapeles(self, texto: str) -> bool:
        """Respaldo nativo de portapapeles en hilo STA de Windows."""
        if self._ventana is None or getattr(self._ventana, "native", None) is None:
            return False
        try:
            import System.Windows.Forms as WinForms
            from System import Action

            form = self._ventana.native

            def _copiar() -> None:
                WinForms.Clipboard.SetText(str(texto or ""))

            if form.InvokeRequired:
                form.Invoke(Action(_copiar))
            else:
                _copiar()
            return True
        except Exception:
            return False

    def copiar_whatsapp_con_pdf(self, datos_presupuesto: dict, texto: str) -> dict:
        """Genera el PDF actual y copia archivo + mensaje corto al portapapeles de Windows."""
        try:
            ruta_pdf = _guardar_pdf_temporal_compartir(datos_presupuesto)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

        if self._ventana is None or getattr(self._ventana, "native", None) is None:
            return {"ok": False, "error": "Ventana nativa no disponible."}

        resultado = {"ok": False, "error": "No se pudo copiar al portapapeles."}
        try:
            from System import Action

            form = self._ventana.native

            def _copiar_ambos() -> None:
                try:
                    _colocar_archivo_y_texto_en_portapapeles(ruta_pdf, str(texto or ""))
                    resultado["ok"] = True
                    resultado["error"] = ""
                    resultado["archivo"] = ruta_pdf.name
                    resultado["ruta"] = str(ruta_pdf)
                except Exception as inner_exc:
                    resultado["error"] = str(inner_exc)

            if form.InvokeRequired:
                form.Invoke(Action(_copiar_ambos))
            else:
                _copiar_ambos()
        except Exception as exc:
            resultado["error"] = str(exc)
        return resultado


def _configurar_eventos_nativos(
    ventana: webview.Window,
    controlador: _ControladorServidor,
    ruta_icono: Path | None = None,
) -> None:
    """Ajusta menús contextuales, ícono oficial, bordes DWM y estado maximizado."""

    def al_mostrar() -> None:
        form = getattr(ventana, "native", None)
        if form is None:
            return
        try:
            _aplicar_icono_ventana_winforms(form, ruta_icono)
            hwnd = int(form.Handle.ToInt64())
            _aplicar_esquinas_redondeadas_win11(hwnd)
            _ajustar_area_maximizada_winforms(form)
        except Exception:
            pass

    def al_cargar() -> None:
        form = getattr(ventana, "native", None)
        if form is None:
            return
        try:
            from System import Action

            def _ajustar_webview() -> None:
                core = getattr(getattr(form, "webview", None), "CoreWebView2", None)
                if core is not None:
                    # Habilitar clic derecho (Copiar / Pegar / Cortar) en campos de texto
                    core.Settings.AreDefaultContextMenusEnabled = True
                    # Deshabilitar atajos nativos del navegador (Ctrl+S, Ctrl+P, F5)
                    core.Settings.AreBrowserAcceleratorKeysEnabled = False

            if form.InvokeRequired:
                form.BeginInvoke(Action(_ajustar_webview))
            else:
                _ajustar_webview()
        except Exception:
            pass

    def al_maximizar() -> None:
        try:
            ventana.evaluate_js("window.__actualizarEstadoVentana && window.__actualizarEstadoVentana(true);")
        except Exception:
            pass

    def al_restaurar() -> None:
        try:
            ventana.evaluate_js("window.__actualizarEstadoVentana && window.__actualizarEstadoVentana(false);")
        except Exception:
            pass

    def al_cerrar() -> None:
        controlador.detener()

    ventana.events.shown += al_mostrar
    ventana.events.loaded += al_cargar
    ventana.events.maximized += al_maximizar
    ventana.events.restored += al_restaurar
    ventana.events.closed += al_cerrar


def _ejecutar_autoprueba(
    ventana: webview.Window,
    evento_carga_app: threading.Event,
    puerto: int,
    resultado: dict,
) -> None:
    """Verifica el motor Chromium, DOM, API y generación de PDF dentro del ejecutable."""
    try:
        if not evento_carga_app.wait(timeout=15.0):
            raise RuntimeError("Tiempo agotado esperando la carga de WebView2 (Chromium).")

        time.sleep(0.35)

        # 1. Verificar API local en vivo
        with urlopen(f"http://127.0.0.1:{puerto}/api/salud", timeout=5) as resp:
            salud = json.loads(resp.read().decode("utf-8"))
        if salud.get("estado") != "ok":
            raise RuntimeError(f"Respuesta inesperada de /api/salud: {salud}")

        # 2. Verificar generación real de PDF vectorial (ReportLab + Pillow + firma)
        solicitud_pdf = Request(
            f"http://127.0.0.1:{puerto}/api/cotizador/vista-previa-pdf",
            data=json.dumps(
                {
                    "fecha_iso": "2026-12-29",
                    "dirigido_a": "CLIENTE AUTOPRUEBA",
                    "renglones": [
                        {
                            "cantidad": 2,
                            "descripcion": "Ventana corrediza de 120cm x 100cm con cristal filtrasol",
                            "precio_unitario": 1850.50,
                        }
                    ],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(solicitud_pdf, timeout=10) as resp_pdf:
            bytes_pdf = resp_pdf.read()
        if not bytes_pdf.startswith(b"%PDF-") or len(bytes_pdf) < 1500:
            raise RuntimeError("El PDF generado dentro del ejecutable no es válido.")

        # 3. Verificar controles y modo escritorio dentro del DOM real de Chromium
        estado_dom = ventana.evaluate_js(
            """
            (() => ({
              modoEscritorio: document.documentElement.classList.contains('modo-escritorio'),
              barraVisible: getComputedStyle(document.getElementById('barra-titulo-escritorio')).display === 'flex',
              textoGuardar: document.getElementById('btn-guardar-pdf')?.getAttribute('aria-label')?.trim(),
              existeDescargarSeparado: Boolean(document.getElementById('btn-descargar-pdf')),
              textoWhatsApp: document.getElementById('btn-copiar-whatsapp')?.getAttribute('aria-label')?.trim(),
              textoPlantilla: document.getElementById('btn-visor-plantilla')?.textContent?.trim(),
              existeIndicadorGuardado: Boolean(document.getElementById('indicador-guardado'))
            }))()
            """
        )
        if not isinstance(estado_dom, dict):
            raise RuntimeError(f"No se pudo inspeccionar el DOM en Chromium: {estado_dom}")
        if not estado_dom.get("modoEscritorio") or not estado_dom.get("barraVisible"):
            raise RuntimeError(f"La barra personalizada de escritorio no está activa: {estado_dom}")
        if estado_dom.get("textoGuardar") != "Guardar y descargar PDF" or estado_dom.get("existeDescargarSeparado"):
            raise RuntimeError(f"El botón unificado de guardado no coincide: {estado_dom}")
        if estado_dom.get("textoWhatsApp") != "Copiar mensaje para WhatsApp":
            raise RuntimeError(f"Falta el botón de WhatsApp: {estado_dom}")
        if estado_dom.get("textoPlantilla") != "Trabajar sobre esta plantilla":
            raise RuntimeError(f"Falta el botón de plantilla: {estado_dom}")

        resultado["ok"] = True
        resultado["dom"] = estado_dom
        resultado["pdf_bytes"] = len(bytes_pdf)
    except Exception as exc:
        resultado["ok"] = False
        resultado["error"] = str(exc)
    finally:
        try:
            ventana.destroy()
        except Exception:
            pass


def iniciar_aplicacion_escritorio(
    modo_autoprueba: bool = False,
    ruta_resultado_autoprueba: str | None = None,
) -> int:
    """Arranca FastAPI en paralelo con WebView2 y abre la ventana nativa Chromium."""
    _configurar_identidad_barra_tareas()
    if not modo_autoprueba and not _verificar_instancia_unica():
        return 0

    # Importar en el hilo principal evita el deadlock con pythonnet/CLR
    import uvicorn
    import webview
    from main import app

    puerto = _obtener_puerto_libre()
    config_uvicorn = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=puerto,
        log_config=None,
        access_log=False,
    )
    controlador = _ControladorServidor(uvicorn.Server(config_uvicorn))
    hilo_servidor = threading.Thread(
        target=controlador.iniciar,
        name="ServidorVidrieriaCentral",
        daemon=True,
    )
    hilo_servidor.start()

    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True

    puente = PuenteVentanaEscritorio(controlador)
    url_inicio = f"http://127.0.0.1:{puerto}/?escritorio=1"

    ventana = webview.create_window(
        title=TITULO_VENTANA,
        html=_HTML_CARGA_INICIAL,
        js_api=puente,
        width=1360,
        height=860,
        min_size=(960, 620),
        frameless=True,
        easy_drag=False,
        shadow=True,
        text_select=True,
        background_color="#f3f2f1",
    )
    ruta_icono = obtener_directorio_static() / "assets" / "icono_vidrieria_central.ico"
    icono_arg = str(ruta_icono) if ruta_icono.exists() else None
    puente.vincular_ventana(ventana)
    _configurar_eventos_nativos(ventana, controlador, ruta_icono)
    carpeta_perfil = str(obtener_carpeta_perfil_webview())

    resultado_prueba: dict = {"ok": False}
    evento_carga_app = threading.Event()
    navegacion_iniciada = threading.Event()

    def _al_cargar_pagina() -> None:
        if navegacion_iniciada.is_set():
            evento_carga_app.set()

    if modo_autoprueba:
        ventana.events.loaded += _al_cargar_pagina

    def _conectar_al_iniciar() -> None:
        if not _esperar_servidor(puerto):
            if modo_autoprueba:
                resultado_prueba["ok"] = False
                resultado_prueba["error"] = controlador.error or "Tiempo agotado iniciando el servidor local."
                try:
                    ventana.destroy()
                except Exception:
                    pass
            return
        navegacion_iniciada.set()
        ventana.load_url(url_inicio)
        if modo_autoprueba:
            _ejecutar_autoprueba(ventana, evento_carga_app, puerto, resultado_prueba)

    try:
        webview.start(
            func=_conectar_al_iniciar,
            gui="edgechromium",
            debug=False,
            private_mode=False,
            storage_path=carpeta_perfil,
            icon=icono_arg,
        )
    finally:
        controlador.detener()

    if modo_autoprueba:
        if ruta_resultado_autoprueba:
            try:
                with open(ruta_resultado_autoprueba, "w", encoding="utf-8") as archivo_res:
                    json.dump(resultado_prueba, archivo_res, ensure_ascii=False, indent=2)
            except OSError:
                pass
        if not resultado_prueba.get("ok"):
            mensaje_err = resultado_prueba.get("error", "Fallo desconocido en autoprueba")
            if sys.__stderr__ is not None:
                sys.__stderr__.write(f"AUTOPRUEBA_ERROR: {mensaje_err}\n")
            return 2
        if sys.__stdout__ is not None:
            sys.__stdout__.write(
                f"AUTOPRUEBA_OK: {json.dumps(resultado_prueba, ensure_ascii=False)}\n"
            )
    return 0


if __name__ == "__main__":
    es_autoprueba = "--autoprueba" in sys.argv
    ruta_salida = None
    if "--autoprueba-salida" in sys.argv:
        idx_arg = sys.argv.index("--autoprueba-salida")
        if idx_arg + 1 < len(sys.argv):
            ruta_salida = sys.argv[idx_arg + 1]
    raise SystemExit(
        iniciar_aplicacion_escritorio(
            modo_autoprueba=es_autoprueba,
            ruta_resultado_autoprueba=ruta_salida,
        )
    )
