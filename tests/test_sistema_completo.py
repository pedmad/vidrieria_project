"""Suite integral de pruebas: cálculos, eficiencia, API, interfaz Chromium y empaquetado."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import uvicorn
import webview

from cotizador import almacenamiento, calculos
from cotizador.schemas import (
    CalculoProductoRapidoEntrada,
    ConfiguracionHoja,
    PresupuestoCalculoEntrada,
    PresupuestoEntrada,
    RenglonCalculoEntrada,
    RenglonEntrada,
)
from main import app

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent


def _puerto_libre() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _peticion_json(url: str, metodo: str = "GET", datos: dict | None = None) -> tuple[int, dict | list]:
    cuerpo = json.dumps(datos).encode("utf-8") if datos is not None else None
    cabeceras = {"Content-Type": "application/json"} if datos is not None else {}
    req = Request(url, data=cuerpo, headers=cabeceras, method=metodo)
    with urlopen(req, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


class PruebasCalculosYEficiencia(unittest.TestCase):
    """Valida precompilación de regex, matemáticas Decimal, casos borde y caché."""

    def test_expresiones_regulares_precompiladas(self) -> None:
        self.assertGreater(len(calculos._OBJETOS_BASE_COMPILADOS), 50)
        for item in calculos._OBJETOS_BASE_COMPILADOS:
            self.assertIsInstance(item[0], re.Pattern)
        for item in calculos._CALIFICADORES_APERTURA_COMPILADOS:
            self.assertIsInstance(item[0], re.Pattern)
        for item in calculos._CALIFICADORES_CRISTAL_COMPILADOS:
            self.assertIsInstance(item[0], re.Pattern)
        self.assertIsInstance(calculos._RE_PARENTESIS, re.Pattern)
        self.assertIsInstance(calculos._RE_NO_LETRAS_ES, re.Pattern)
        self.assertIsInstance(calculos._RE_ESPACIOS, re.Pattern)

    def test_rendimiento_resumen_precompilado(self) -> None:
        renglones = [
            (Decimal("2"), "Ventana corrediza de 120cm x 100cm con cristal filtrasol 6mm"),
            (Decimal("1"), "Puerta abatible en aluminio negro con cristal templado"),
            (Decimal("3"), "Espejo biselado de 80cm x 60cm"),
            (Decimal("1"), "Herraje especial importado (acero inoxidable)"),
        ]
        inicio = time.perf_counter()
        for _ in range(400):
            resumen, objetos = calculos.generar_resumen_conceptos(renglones)
        duracion = time.perf_counter() - inicio

        self.assertLess(duracion, 0.8, f"El cálculo tardó demasiado: {duracion:.3f}s")
        self.assertEqual(
            resumen,
            "suministro e instalación de ventanas corredizas con cristal filtrasol, "
            "puerta abatible con cristal templado, espejos biselados y herraje",
        )
        self.assertEqual(len(objetos), 4)

    def test_casos_borde_resumen_y_conjuncion_e(self) -> None:
        # Entradas vacías
        res_vacio, obj_vacio = calculos.generar_resumen_conceptos([], prefijo="suministro de")
        self.assertEqual(res_vacio, "suministro de")
        self.assertEqual(obj_vacio, [])

        # Conjunción 'e' cuando la última palabra inicia con 'i' / 'hi'
        res_e, _ = calculos.generar_resumen_conceptos(
            [
                (Decimal("1"), "Ventana fija de 100x100"),
                (Decimal("1"), "Instalación en altura especial"),
            ],
            prefijo="",
        )
        self.assertIn(" e instalacion", calculos._normalizar_busqueda(res_e))

    def test_calculo_presupuesto_un_solo_paso_con_renglones_parciales(self) -> None:
        # Simula edición en vivo: una fila con texto y otra fila recién agregada vacía
        entrada_viva = PresupuestoCalculoEntrada(
            fecha_iso=date(2026, 12, 29),
            dirigido_a="",
            resumen_cotizacion="",
            prefijo_resumen="suministro e instalación de",
            resumen_automatico=True,
            renglones=[
                RenglonCalculoEntrada(
                    cantidad=Decimal("2"),
                    descripcion="Cancel de baño corredizo con cristal templado",
                    precio_unitario=Decimal("4250.50"),
                ),
                RenglonCalculoEntrada(
                    cantidad=Decimal("1"),
                    descripcion="",
                    precio_unitario=Decimal("0"),
                ),
            ],
        )
        calc = calculos.calcular_presupuesto(entrada_viva)
        self.assertEqual(calc.importe_subtotal, Decimal("8501.00"))
        self.assertEqual(calc.iva_total, Decimal("1360.16"))
        self.assertEqual(calc.total, Decimal("9861.16"))
        # La fila vacía NO debe contaminar el resumen con palabras falsas como 'concepto'
        self.assertEqual(
            calc.resumen_cotizacion,
            "suministro e instalación de canceles de baño corredizos con cristal templado",
        )
        self.assertEqual(calc.nombre_archivo, "PRESUP")

        # Si todas las filas están vacías mientras inicia el formulario, resumen queda vacío
        entrada_vacia = PresupuestoCalculoEntrada(
            renglones=[RenglonCalculoEntrada(cantidad=Decimal("1"), descripcion="", precio_unitario=Decimal("0"))]
        )
        calc_vacio = calculos.calcular_presupuesto(entrada_vacia)
        self.assertEqual(calc_vacio.resumen_cotizacion, "")
        self.assertEqual(calc_vacio.total_en_letras, "cero pesos 00/100 MN")

    def test_producto_rapido_limites_y_conversion_cm_m2(self) -> None:
        salida = calculos.calcular_producto_rapido(
            CalculoProductoRapidoEntrada(
                tipo_producto="Ventana",
                ancho=Decimal("150"),
                alto=Decimal("120"),
                unidad="cm",
                cantidad=Decimal("2"),
                modo_precio="por_m2",
                precio_base=Decimal("1000"),
                porcentaje_merma=Decimal("10"),
            )
        )
        # Área = (150 * 120) / 10000 = 1.8000 m²; con 10% merma = 1.9800 m² -> $1,980.00 c/u
        self.assertEqual(salida.area_unitaria_m2, Decimal("1.8000"))
        self.assertEqual(salida.area_con_merma_m2, Decimal("1.9800"))
        self.assertEqual(salida.precio_unitario_sugerido, Decimal("1980.00"))
        self.assertEqual(salida.importe_estimado, Decimal("3960.00"))

        with self.assertRaises(ValueError):
            calculos.calcular_producto_rapido(
                CalculoProductoRapidoEntrada(
                    tipo_producto="Fachada",
                    ancho=Decimal("25"),
                    alto=Decimal("2"),
                    unidad="m",
                    precio_base=Decimal("1000"),
                )
            )

    def test_cache_configuracion_y_aislamiento_contra_mutaciones(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            anterior = os.environ.get("VIDRIERIA_PRESUPUESTOS_DIR")
            os.environ["VIDRIERIA_PRESUPUESTOS_DIR"] = tmp
            try:
                cfg1 = almacenamiento.cargar_configuracion_hoja()
                cfg1.clientes_frecuentes.append("MUTACION EXTERNA NO GUARDADA")
                cfg2 = almacenamiento.cargar_configuracion_hoja()
                self.assertNotIn("MUTACION EXTERNA NO GUARDADA", cfg2.clientes_frecuentes)

                almacenamiento.registrar_cliente_frecuente("Constructora Orizaba")
                cfg3 = almacenamiento.cargar_configuracion_hoja()
                self.assertIn("Constructora Orizaba", cfg3.clientes_frecuentes)

                # Seguridad contra path traversal
                with self.assertRaises(ValueError):
                    almacenamiento.obtener_ruta_pdf("../secreto.pdf")
            finally:
                if anterior is None:
                    os.environ.pop("VIDRIERIA_PRESUPUESTOS_DIR", None)
                else:
                    os.environ["VIDRIERIA_PRESUPUESTOS_DIR"] = anterior


class PruebasApiEInterfazChromium(unittest.TestCase):
    """Pruebas reales sobre Uvicorn + motor Chromium (WebView2)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp_dir = tempfile.mkdtemp(prefix="vidrieria_test_")
        cls._env_prev = os.environ.get("VIDRIERIA_PRESUPUESTOS_DIR")
        os.environ["VIDRIERIA_PRESUPUESTOS_DIR"] = cls._tmp_dir

        cls.puerto = _puerto_libre()
        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=cls.puerto,
            log_config=None,
            access_log=False,
        )
        cls.servidor = uvicorn.Server(config)
        cls.hilo = threading.Thread(target=cls.servidor.run, daemon=True)
        cls.hilo.start()

        inicio = time.monotonic()
        while time.monotonic() - inicio < 10:
            try:
                with socket.create_connection(("127.0.0.1", cls.puerto), timeout=0.2):
                    break
            except OSError:
                time.sleep(0.02)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.servidor.should_exit = True
        if cls._env_prev is None:
            os.environ.pop("VIDRIERIA_PRESUPUESTOS_DIR", None)
        else:
            os.environ["VIDRIERIA_PRESUPUESTOS_DIR"] = cls._env_prev
        shutil.rmtree(cls._tmp_dir, ignore_errors=True)

    def test_api_guardar_descargar_renombrar_y_eliminar(self) -> None:
        base = f"http://127.0.0.1:{self.puerto}"

        # 1. Validación estricta rechaza descripción vacía al guardar (422)
        req_invalido = Request(
            f"{base}/api/presupuestos/guardar",
            data=json.dumps(
                {
                    "fecha_iso": "2026-12-29",
                    "dirigido_a": "CLIENTE",
                    "renglones": [{"cantidad": 1, "descripcion": "", "precio_unitario": 100}],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as ctx:
            urlopen(req_invalido, timeout=5)
        self.assertEqual(ctx.exception.code, 422)

        # 2. Guardar presupuesto válido
        status, guardado = _peticion_json(
            f"{base}/api/presupuestos/guardar",
            metodo="POST",
            datos={
                "fecha_iso": "2026-12-29",
                "dirigido_a": "CLÍNICA SANTA MARÍA",
                "renglones": [
                    {
                        "cantidad": 3,
                        "descripcion": "Ventana corrediza de 150cm x 120cm con cristal filtrasol",
                        "precio_unitario": 2100,
                    }
                ],
            },
        )
        self.assertEqual(status, 200)
        assert isinstance(guardado, dict)
        self.assertEqual(
            guardado["resumen_cotizacion"],
            "suministro e instalación de ventanas corredizas con cristal filtrasol",
        )

        # 3. Descargar copia directa desde el archivo guardado (sin regenerar PDF)
        url_descarga = f"{base}{guardado['url_pdf']}&descargar=true"
        with urlopen(url_descarga, timeout=5) as resp_pdf:
            disp = resp_pdf.headers.get("Content-Disposition", "")
            pdf_bytes = resp_pdf.read()
        self.assertIn("attachment", disp)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))

        # 4. Renombrar y eliminar
        _, renombrado = _peticion_json(
            f"{base}/api/presupuestos/renombrar",
            metodo="PATCH",
            datos={"id_archivo": guardado["id_archivo"], "nuevo_nombre": "PRESUP CLINICA RENOMBRADO"},
        )
        assert isinstance(renombrado, dict)
        self.assertIn("PRESUP CLINICA RENOMBRADO", renombrado["nombre_pdf"])

        req_del = Request(
            f"{base}/api/presupuestos?id={quote(renombrado['id_archivo'], safe='')}",
            method="DELETE",
        )
        with urlopen(req_del, timeout=5) as resp_del:
            self.assertEqual(resp_del.status, 200)

    def test_flujo_completo_en_chromium_real(self) -> None:
        """Prueba en WebView2 real: 1 solo viaje, sin guardar, localStorage, Ctrl+S, WhatsApp y plantilla."""
        base = f"http://127.0.0.1:{self.puerto}"
        resultado: dict = {"ok": False}
        evento_carga = threading.Event()
        carpeta_descargas_prueba = Path(self._tmp_dir) / "descargas_prueba"
        carpeta_descargas_prueba.mkdir(parents=True, exist_ok=True)

        class PuentePrueba:
            def __init__(self) -> None:
                self.copias_descargadas: list[str] = []
                self.portapapeles_texto: str = ""

            def copiar_a_descargas(self, id_archivo: str) -> str:
                origen = almacenamiento.obtener_ruta_pdf(id_archivo)
                destino = carpeta_descargas_prueba / origen.name
                shutil.copy2(origen, destino)
                self.copias_descargadas.append(str(destino))
                return str(destino)

            def copiar_portapapeles(self, texto: str) -> bool:
                self.portapapeles_texto = texto
                return True

            def esta_maximizada(self) -> bool:
                return False

        puente = PuentePrueba()
        ventana = webview.create_window(
            title="Prueba E2E Vidriería Central",
            url=f"{base}/?escritorio=1",
            js_api=puente,
            width=1280,
            height=800,
            frameless=True,
        )
        ventana.events.loaded += lambda: evento_carga.set()

        def flujo() -> None:
            try:
                if not evento_carga.wait(timeout=15.0):
                    raise RuntimeError("No cargó WebView2")
                time.sleep(0.35)

                # Limpiar cualquier borrador previo de localStorage
                ventana.evaluate_js(
                    "localStorage.removeItem('vidrieria_central_borrador_v1'); limpiarFormulario(false);"
                )
                time.sleep(0.2)

                # Instrumentar window.fetch para contar llamadas reales al servidor
                ventana.evaluate_js(
                    """
                    window.__conteoRutas = {};
                    const _fetchOrig = window.fetch.bind(window);
                    window.fetch = (...args) => {
                      const ruta = String(args[0] || '').split('?')[0];
                      window.__conteoRutas[ruta] = (window.__conteoRutas[ruta] || 0) + 1;
                      return _fetchOrig(...args);
                    };
                    true;
                    """
                )

                # 1. Editar cliente y concepto -> verificar indicador 'Sin guardar', respaldo y UN SOLO VIAJE
                ventana.evaluate_js(
                    """
                    (() => {
                      const dir = document.getElementById('input-dirigido');
                      dir.value = 'ARQ. ROBERTO MENDOZA';
                      dir.dispatchEvent(new Event('input', { bubbles: true }));

                      const fila = document.querySelector('#tbody-renglones tr');
                      const cant = fila.querySelector('.inp-cant');
                      const desc = fila.querySelector('.inp-desc');
                      const precio = fila.querySelector('.inp-precio');

                      cant.value = '2';
                      cant.dispatchEvent(new Event('input', { bubbles: true }));
                      desc.value = 'Ventana corrediza con cristal templado';
                      desc.dispatchEvent(new Event('input', { bubbles: true }));
                      precio.value = '1500';
                      precio.dispatchEvent(new Event('input', { bubbles: true }));
                      return true;
                    })()
                    """
                )

                # Esperar al debounce único (160ms) + respuesta local
                time.sleep(0.45)

                chequeo_edicion = ventana.evaluate_js(
                    """
                    (() => ({
                      indicadorVisible: !document.getElementById('indicador-guardado').hidden,
                      indicadorTexto: document.getElementById('indicador-guardado').textContent.trim(),
                      tituloVentana: document.title,
                      borradorRaw: localStorage.getItem('vidrieria_central_borrador_v1'),
                      resumen: document.getElementById('input-resumen').value,
                      total: document.getElementById('res-total').textContent,
                      viajesCalcular: window.__conteoRutas['/api/cotizador/calcular'] || 0,
                      viajesResumenSeparado: window.__conteoRutas['/api/cotizador/generar-resumen'] || 0
                    }))()
                    """
                )
                if not chequeo_edicion["indicadorVisible"] or chequeo_edicion["indicadorTexto"] != "Sin guardar":
                    raise RuntimeError(f"Indicador sin guardar falló: {chequeo_edicion}")
                if not chequeo_edicion["tituloVentana"].startswith("● "):
                    raise RuntimeError(f"Título sin punto de cambios pendientes: {chequeo_edicion}")
                if not chequeo_edicion["borradorRaw"]:
                    raise RuntimeError("No se guardó el respaldo automático en localStorage.")
                if chequeo_edicion["viajesCalcular"] != 1 or chequeo_edicion["viajesResumenSeparado"] != 0:
                    raise RuntimeError(f"No se cumplió un solo viaje al servidor: {chequeo_edicion}")
                if "ventanas corredizas con cristal templado" not in chequeo_edicion["resumen"]:
                    raise RuntimeError(f"Resumen autogenerado incorrecto: {chequeo_edicion}")
                if chequeo_edicion["total"] != "$3,480.00":
                    raise RuntimeError(f"Total incorrecto: {chequeo_edicion}")

                # 2. Verificar recuperación contra pérdidas recargando la página sin haber guardado
                # y comprobar que sin la clase 'modo-escritorio' (navegador web) la barra custom se oculta
                evento_carga.clear()
                ventana.load_url(f"{base}/?escritorio=1&recarga=1")
                if not evento_carga.wait(timeout=10.0):
                    raise RuntimeError("No recargó la página para probar recuperación.")
                time.sleep(0.45)

                chequeo_recuperado = ventana.evaluate_js(
                    """
                    (() => {
                      document.documentElement.classList.remove('modo-escritorio');
                      const ocultaSinClaseEscritorio =
                        getComputedStyle(document.getElementById('barra-titulo-escritorio')).display === 'none';
                      document.documentElement.classList.add('modo-escritorio');
                      const visibleConClaseEscritorio =
                        getComputedStyle(document.getElementById('barra-titulo-escritorio')).display === 'flex';
                      return {
                        ocultaSinClaseEscritorio,
                        visibleConClaseEscritorio,
                        dirigido: document.getElementById('input-dirigido').value,
                        desc: document.querySelector('#tbody-renglones .inp-desc')?.value,
                        precio: document.querySelector('#tbody-renglones .inp-precio')?.value,
                        indicadorTexto: document.getElementById('indicador-guardado').textContent.trim()
                      };
                    })()
                    """
                )
                if not chequeo_recuperado["ocultaSinClaseEscritorio"] or not chequeo_recuperado["visibleConClaseEscritorio"]:
                    raise RuntimeError(f"Visibilidad condicional de barra custom falló: {chequeo_recuperado}")
                if chequeo_recuperado["dirigido"] != "ARQ. ROBERTO MENDOZA":
                    raise RuntimeError(f"No se recuperó el destinatario desde localStorage: {chequeo_recuperado}")
                if chequeo_recuperado["desc"] != "Ventana corrediza con cristal templado":
                    raise RuntimeError(f"No se recuperó el concepto desde localStorage: {chequeo_recuperado}")
                if chequeo_recuperado["indicadorTexto"] != "Sin guardar":
                    raise RuntimeError(f"Tras recuperar borrador debe marcar Sin guardar: {chequeo_recuperado}")

                # 3. Probar Copiar mensaje para WhatsApp

                ventana.evaluate_js(
                    """
                    window.__ultimoTextoCopiado = '';
                    navigator.clipboard.writeText = async (txt) => { window.__ultimoTextoCopiado = txt; };
                    document.getElementById('btn-copiar-whatsapp').click();
                    true;
                    """
                )
                time.sleep(0.4)
                texto_wa = ventana.evaluate_js("window.__ultimoTextoCopiado") or puente.portapapeles_texto
                for fragmento in (
                    "*VIDRIERIA CENTRAL*",
                    "*ARQ. ROBERTO MENDOZA*",
                    "• *2* × Ventana corrediza con cristal templado",
                    "*Total: $3,480.00 MXN*",
                    "tres mil cuatrocientos ochenta pesos 00/100 MN",
                    "LIC MARIAN CORONADO CARMONA",
                ):
                    if fragmento not in texto_wa:
                        raise RuntimeError(f"Falta '{fragmento}' en mensaje de WhatsApp:\n{texto_wa}")

                # 4. Probar atajo Ctrl + S (guarda PDF + descarga copia + limpia borrador + marca Guardado)
                ventana.evaluate_js(
                    """
                    document.dispatchEvent(new KeyboardEvent('keydown', {
                      key: 's',
                      ctrlKey: true,
                      bubbles: true,
                      cancelable: true
                    }));
                    true;
                    """
                )
                time.sleep(0.65)

                chequeo_guardado = ventana.evaluate_js(
                    """
                    (() => ({
                      indicadorTexto: document.getElementById('indicador-guardado').textContent.trim(),
                      borradorDespuesDeGuardar: localStorage.getItem('vidrieria_central_borrador_v1'),
                      idActual: estado.idArchivoActual
                    }))()
                    """
                )
                if chequeo_guardado["indicadorTexto"] != "Guardado":
                    raise RuntimeError(f"Después de Ctrl+S el indicador no cambió a Guardado: {chequeo_guardado}")
                if chequeo_guardado["borradorDespuesDeGuardar"] is not None:
                    raise RuntimeError("El borrador en localStorage no se limpió después de guardar.")
                if len(puente.copias_descargadas) != 1 or not Path(puente.copias_descargadas[0]).exists():
                    raise RuntimeError(f"El botón unificado no descargó la copia PDF: {puente.copias_descargadas}")

                id_original = chequeo_guardado["idActual"]

                # 5. Probar 'Trabajar sobre esta plantilla' en Archivos guardados
                ventana.evaluate_js("cambiarPestana('archivos'); true;")
                time.sleep(0.4)
                ventana.evaluate_js(
                    """
                    document.querySelector('.tarjeta-archivo')?.click();
                    document.getElementById('btn-visor-plantilla')?.click();
                    true;
                    """
                )
                time.sleep(0.45)

                chequeo_plantilla = ventana.evaluate_js(
                    """
                    (() => ({
                      idActual: estado.idArchivoActual,
                      dirigido: document.getElementById('input-dirigido').value,
                      desc: document.querySelector('#tbody-renglones .inp-desc')?.value,
                      precio: document.querySelector('#tbody-renglones .inp-precio')?.value,
                      estadoEdicion: document.getElementById('estado-edicion').textContent,
                      indicadorTexto: document.getElementById('indicador-guardado').textContent.trim()
                    }))()
                    """
                )
                if chequeo_plantilla["idActual"] is not None:
                    raise RuntimeError(f"La plantilla conservó idArchivoActual (sobrescribiría!): {chequeo_plantilla}")
                if chequeo_plantilla["dirigido"] != "":
                    raise RuntimeError(f"La plantilla debería iniciar con destinatario limpio: {chequeo_plantilla}")
                if chequeo_plantilla["desc"] != "Ventana corrediza con cristal templado":
                    raise RuntimeError(f"La plantilla no copió los conceptos: {chequeo_plantilla}")
                if chequeo_plantilla["indicadorTexto"] != "Sin guardar":
                    raise RuntimeError(f"La plantilla nueva debe marcarse Sin guardar: {chequeo_plantilla}")

                # Guardar el nuevo presupuesto creado desde la plantilla y comprobar que ambos existen
                ventana.evaluate_js(
                    """
                    const dir = document.getElementById('input-dirigido');
                    dir.value = 'HOTEL PLAZA ORIZABA';
                    dir.dispatchEvent(new Event('input', { bubbles: true }));
                    document.getElementById('btn-guardar-pdf').click();
                    true;
                    """
                )
                time.sleep(0.65)

                archivos_disco = almacenamiento.listar_presupuestos()
                ids_en_disco = {a.id_archivo for a in archivos_disco}
                if id_original not in ids_en_disco or len(archivos_disco) < 2:
                    raise RuntimeError(
                        f"Trabajar sobre plantilla no creó un archivo independiente: {ids_en_disco}"
                    )

                resultado["ok"] = True
            except Exception as exc:
                resultado["ok"] = False
                resultado["error"] = str(exc)
            finally:
                ventana.destroy()

        webview.start(
            func=flujo,
            gui="edgechromium",
            debug=False,
            private_mode=False,
            storage_path=str(Path(self._tmp_dir) / "webview_test_profile"),
        )
        self.assertTrue(resultado.get("ok"), resultado.get("error"))


class PruebasEjecutablePortableEInstalador(unittest.TestCase):
    """Verifica los binarios reales en dist/ si ya fueron construidos."""

    def test_ejecutable_portable_y_instalador_silencioso(self) -> None:
        exe_portable = RAIZ_PROYECTO / "dist" / "VidrieriaCentral_Portable" / "VidrieriaCentral.exe"
        exe_instalador = RAIZ_PROYECTO / "dist" / "Instalador_VidrieriaCentral.exe"
        self.assertTrue(exe_portable.exists(), f"No existe {exe_portable}")
        self.assertTrue(exe_instalador.exists(), f"No existe {exe_instalador}")

        with tempfile.TemporaryDirectory(prefix="vidrieria_e2e_bin_") as tmp:
            tmp_path = Path(tmp)

            # 1. Probar VidrieriaCentral.exe portable real (--autoprueba)
            carpeta_presup_portable = exe_portable.parent / "Presupuestos"
            existia_presup_portable = carpeta_presup_portable.exists()
            salida_portable = tmp_path / "autoprueba_portable.json"
            env_portable = os.environ.copy()
            env_portable.pop("VIDRIERIA_PRESUPUESTOS_DIR", None)
            try:
                proc_port = subprocess.run(
                    [str(exe_portable), "--autoprueba", "--autoprueba-salida", str(salida_portable)],
                    env=env_portable,
                    timeout=45,
                )
                self.assertEqual(proc_port.returncode, 0, "VidrieriaCentral.exe portable falló autoprueba")
                self.assertTrue(
                    carpeta_presup_portable.exists(),
                    "El modo portable debe crear su carpeta Presupuestos junto al ejecutable",
                )
            finally:
                if not existia_presup_portable and carpeta_presup_portable.exists():
                    shutil.rmtree(carpeta_presup_portable, ignore_errors=True)
            datos_port = json.loads(salida_portable.read_text(encoding="utf-8"))
            self.assertTrue(datos_port.get("ok"), datos_port)

            # 2. Probar Instalador_VidrieriaCentral.exe instalando en carpeta limpia temporal
            destino_instalacion = tmp_path / "ProgramaInstalado"
            proc_inst = subprocess.run(
                [
                    str(exe_instalador),
                    "--silencioso",
                    "--sin-accesos",
                    "--sin-registro",
                    "--destino",
                    str(destino_instalacion),
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(proc_inst.returncode, 0, proc_inst.stderr)

            exe_instalado = destino_instalacion / "VidrieriaCentral.exe"
            marca_instalado = destino_instalacion / ".modo_instalado"
            self.assertTrue(exe_instalado.exists(), "El instalador no extrajo VidrieriaCentral.exe")
            self.assertTrue(marca_instalado.exists(), "El instalador no creó .modo_instalado")

            # 3. Ejecutar el VidrieriaCentral.exe recién instalado
            salida_inst = tmp_path / "autoprueba_instalado.json"
            env_inst = os.environ.copy()
            env_inst["VIDRIERIA_PRESUPUESTOS_DIR"] = str(tmp_path / "PresupuestosInstalado")
            proc_app_inst = subprocess.run(
                [str(exe_instalado), "--autoprueba", "--autoprueba-salida", str(salida_inst)],
                env=env_inst,
                timeout=45,
            )
            self.assertEqual(proc_app_inst.returncode, 0, "El ejecutable instalado falló autoprueba")
            datos_inst = json.loads(salida_inst.read_text(encoding="utf-8"))
            self.assertTrue(datos_inst.get("ok"), datos_inst)


if __name__ == "__main__":
    unittest.main(verbosity=2)
