/* Lógica de interfaz — Vidriería Central Presupuestos */

const CLAVE_BORRADOR_LOCAL = "vidrieria_central_borrador_v1";
const TITULO_BASE_APP = "Vidriería Central — Presupuestos";

const estado = {
  idArchivoActual: null,
  config: null,
  renglones: [{ cantidad: "1", descripcion: "", precio_unitario: "" }],
  archivos: [],
  archivoSeleccionado: null,
  nombreEditadoManualmente: false,
  resumenEditadoManualmente: false,
  clientesModalTemporal: [],
  ultimoCalculado: null,
  huellaBaseGuardada: "",
  esDocumentoGuardado: false,
  hayCambiosSinGuardar: false,
  suprimirRegistroCambios: false,
  ventanaMaximizada: false,
  calculoTimer: null,
  calculoAbortController: null,
  notificacionTimer: null,
  whatsappBtnTimer: null,
  zoom: 1,
  panX: 0,
  panY: 0,
  tooltipTimer: null,
  tooltipObjetivo: null,
};

const MESES_ES = [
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
];

function $(id) {
  return document.getElementById(id);
}

function esModoEscritorio() {
  return (
    document.documentElement.classList.contains("modo-escritorio") ||
    Boolean(window.pywebview && window.pywebview.api)
  );
}

function escaparHtml(texto) {
  return String(texto ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function fechaHoyIso() {
  const ahora = new Date();
  const y = ahora.getFullYear();
  const m = String(ahora.getMonth() + 1).padStart(2, "0");
  const d = String(ahora.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function formatearMoneda(numero) {
  const valor = Number.isFinite(numero) ? numero : 0;
  return new Intl.NumberFormat("es-MX", {
    style: "currency",
    currency: "MXN",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(valor);
}

function formatearFechaHoja(fechaIso) {
  if (!fechaIso) return "—";
  const [y, m, d] = fechaIso.split("-").map(Number);
  if (!y || !m || !d) return fechaIso;
  const ciudad = (estado.config?.ciudad_base || "Orizaba, Ver.").replace(/,+$/, "");
  return `${ciudad}, ${d} de ${MESES_ES[m]} de ${y}`;
}

function formatearMesClave(mesClave) {
  if (!/^\d{4}-\d{2}$/.test(mesClave || "")) return mesClave || "Sin fecha";
  const [y, m] = mesClave.split("-").map(Number);
  const nombre = MESES_ES[m] || "";
  return `${nombre.charAt(0).toUpperCase()}${nombre.slice(1)} ${y}`;
}

function generarNombrePredeterminado(dirigidoA) {
  const cliente = String(dirigidoA || "").replace(/\s+/g, " ").trim().toUpperCase();
  if (!cliente) return "PRESUP";
  if (cliente === "PRESUP" || cliente.startsWith("PRESUP ")) return cliente;
  return `PRESUP ${cliente}`;
}

function sincronizarNombreArchivoAuto() {
  if (estado.nombreEditadoManualmente) return;
  $("input-nombre-archivo").value = generarNombrePredeterminado($("input-dirigido").value);
}

function mostrarNotificacion(mensaje, esError = false) {
  const el = $("notificacion");
  el.textContent = mensaje;
  el.classList.toggle("error", esError);
  el.hidden = false;
  clearTimeout(estado.notificacionTimer);
  estado.notificacionTimer = setTimeout(() => {
    el.hidden = true;
  }, 3600);
}

function mostrarErrorFormulario(mensaje) {
  const el = $("error-formulario");
  if (!mensaje) {
    el.hidden = true;
    el.textContent = "";
    return;
  }
  el.textContent = mensaje;
  el.hidden = false;
}

/* ==================== ESTADO SIN GUARDAR Y RESPALDO EN LOCALSTORAGE ==================== */
function obtenerHuellaFormulario() {
  return JSON.stringify({
    idArchivo: estado.idArchivoActual || null,
    fecha: $("input-fecha").value || "",
    dirigido: $("input-dirigido").value.trim(),
    nombreArchivo: $("input-nombre-archivo").value.trim(),
    nombreManual: estado.nombreEditadoManualmente,
    prefijo: $("select-prefijo-resumen").value,
    resumenManual: estado.resumenEditadoManualmente,
    resumen: estado.resumenEditadoManualmente ? $("input-resumen").value.trim() : "",
    tamanoHoja: $("select-tamano-hoja").value || "carta",
    renglones: estado.renglones.map((r) => ({
      cantidad: String(r.cantidad ?? "").trim(),
      descripcion: String(r.descripcion ?? "").trim(),
      precio_unitario: String(r.precio_unitario ?? "").trim(),
    })),
  });
}

function formularioTieneContenidoRelevante() {
  if (estado.idArchivoActual) return true;
  if ($("input-dirigido").value.trim().length > 0) return true;
  if (estado.nombreEditadoManualmente && $("input-nombre-archivo").value.trim() !== "PRESUP") {
    return true;
  }
  if (estado.resumenEditadoManualmente && $("input-resumen").value.trim().length > 0) return true;
  if (estado.renglones.length > 1) return true;
  const primero = estado.renglones[0];
  if (!primero) return false;
  return (
    String(primero.descripcion || "").trim().length > 0 ||
    String(primero.precio_unitario || "").trim().length > 0 ||
    (String(primero.cantidad || "1").trim() !== "1" && String(primero.cantidad || "").trim() !== "")
  );
}

function guardarRespaldoLocal() {
  try {
    if (!estado.hayCambiosSinGuardar || !formularioTieneContenidoRelevante()) {
      localStorage.removeItem(CLAVE_BORRADOR_LOCAL);
      return;
    }
    const borrador = {
      version: 1,
      guardadoEn: new Date().toISOString(),
      idArchivoActual: estado.idArchivoActual,
      estadoEdicionTexto: $("estado-edicion").textContent,
      fechaIso: $("input-fecha").value || fechaHoyIso(),
      dirigidoA: $("input-dirigido").value,
      nombreArchivo: $("input-nombre-archivo").value,
      nombreEditadoManualmente: estado.nombreEditadoManualmente,
      prefijoResumen: $("select-prefijo-resumen").value,
      resumenCotizacion: $("input-resumen").value,
      resumenEditadoManualmente: estado.resumenEditadoManualmente,
      tamanoHoja: $("select-tamano-hoja").value || "carta",
      renglones: estado.renglones.map((r) => ({
        cantidad: String(r.cantidad ?? "1"),
        descripcion: String(r.descripcion ?? ""),
        precio_unitario: String(r.precio_unitario ?? ""),
      })),
    };
    localStorage.setItem(CLAVE_BORRADOR_LOCAL, JSON.stringify(borrador));
  } catch {
    // Si el navegador restringe localStorage, continúa sin interrumpir al usuario
  }
}

function eliminarRespaldoLocal() {
  try {
    localStorage.removeItem(CLAVE_BORRADOR_LOCAL);
  } catch {
    // Ignorar fallo de almacenamiento restringido
  }
}

function restaurarRespaldoLocalSiExiste() {
  try {
    const crudo = localStorage.getItem(CLAVE_BORRADOR_LOCAL);
    if (!crudo) return false;
    const borrador = JSON.parse(crudo);
    if (!borrador || !Array.isArray(borrador.renglones) || borrador.renglones.length === 0) {
      localStorage.removeItem(CLAVE_BORRADOR_LOCAL);
      return false;
    }

    estado.suprimirRegistroCambios = true;
    estado.idArchivoActual = borrador.idArchivoActual || null;
    estado.nombreEditadoManualmente = Boolean(borrador.nombreEditadoManualmente);
    estado.resumenEditadoManualmente = Boolean(borrador.resumenEditadoManualmente);
    $("input-fecha").value = borrador.fechaIso || fechaHoyIso();
    $("input-dirigido").value = borrador.dirigidoA || "";
    $("input-nombre-archivo").value =
      borrador.nombreArchivo || generarNombrePredeterminado(borrador.dirigidoA || "");
    $("select-prefijo-resumen").value = borrador.prefijoResumen ?? "suministro e instalación de";
    $("input-resumen").value = borrador.resumenCotizacion || "";
    $("select-tamano-hoja").value =
      borrador.tamanoHoja || estado.config?.tamano_hoja_por_defecto || "carta";
    $("estado-edicion").textContent =
      borrador.estadoEdicionTexto || "Borrador recuperado automáticamente";

    estado.renglones = borrador.renglones.map((r) => ({
      cantidad: String(r.cantidad ?? "1"),
      descripcion: String(r.descripcion ?? ""),
      precio_unitario: String(r.precio_unitario ?? ""),
    }));

    estado.esDocumentoGuardado = false;
    estado.huellaBaseGuardada = null;
    estado.suprimirRegistroCambios = false;

    renderizarTablaEditor();
    actualizarEstadoSinGuardar();
    return true;
  } catch {
    eliminarRespaldoLocal();
    return false;
  }
}

function actualizarIndicadoresVentana() {
  const titulo = estado.hayCambiosSinGuardar ? `● ${TITULO_BASE_APP}` : TITULO_BASE_APP;
  document.title = titulo;
  const barraTexto = $("barra-titulo-texto");
  if (barraTexto) barraTexto.textContent = titulo;
}

function actualizarEstadoSinGuardar() {
  if (estado.suprimirRegistroCambios) return;

  const huellaActual = obtenerHuellaFormulario();
  const modificado =
    estado.huellaBaseGuardada === null || huellaActual !== estado.huellaBaseGuardada;
  estado.hayCambiosSinGuardar = modificado;

  const pildora = $("indicador-guardado");
  if (pildora) {
    pildora.classList.remove("sin-guardar", "guardado");
    if (estado.hayCambiosSinGuardar) {
      pildora.textContent = "Sin guardar";
      pildora.classList.add("sin-guardar");
      pildora.hidden = false;
    } else if (estado.esDocumentoGuardado) {
      pildora.textContent = "Guardado";
      pildora.classList.add("guardado");
      pildora.hidden = false;
    } else {
      pildora.hidden = true;
    }
  }

  actualizarIndicadoresVentana();
  guardarRespaldoLocal();
}

function marcarEstadoLimpio(guardado = false) {
  estado.esDocumentoGuardado = guardado;
  estado.huellaBaseGuardada = obtenerHuellaFormulario();
  estado.hayCambiosSinGuardar = false;
  eliminarRespaldoLocal();
  actualizarEstadoSinGuardar();
}

function confirmarDescartarCambios(mensaje) {
  if (!estado.hayCambiosSinGuardar || !formularioTieneContenidoRelevante()) {
    return true;
  }
  return window.confirm(mensaje);
}

/* ==================== NAVEGACIÓN POR PESTAÑAS ==================== */
function cambiarPestana(nombre) {
  document.querySelectorAll(".pestana").forEach((btn) => {
    const activa = btn.dataset.tab === nombre;
    btn.classList.toggle("activa", activa);
    btn.setAttribute("aria-selected", String(activa));
  });

  $("vista-presupuesto").hidden = nombre !== "presupuesto";
  $("vista-producto").hidden = nombre !== "producto";
  $("vista-archivos").hidden = nombre !== "archivos";

  if (nombre === "archivos") {
    cargarArchivosGuardados();
  }
}

/* ==================== CONFIGURACIÓN Y CLIENTES FRECUENTES ==================== */
function aplicarConfiguracionEnUI() {
  const cfg = estado.config;
  if (!cfg) return;
  $("texto-frase-fija").textContent = cfg.frase_inicial_fija;
  $("prev-frase-fija").textContent = cfg.frase_inicial_fija;
  $("prev-direccion").textContent = cfg.direccion;
  $("prev-telefonos").textContent = cfg.telefonos;
  $("prev-correo").textContent = cfg.correo;
  $("prev-condiciones").textContent = cfg.nota_condiciones;
  $("prev-firmante").textContent = cfg.nombre_firmante.toUpperCase();
  actualizarVistaPreviaLocal();
}

async function cargarConfiguracion(aplicarTamanoPorDefecto = true) {
  const res = await fetch("/api/configuracion-hoja");
  if (!res.ok) throw new Error("No se pudo cargar la configuración de la hoja.");
  estado.config = await res.json();
  if (aplicarTamanoPorDefecto) {
    $("select-tamano-hoja").value = estado.config.tamano_hoja_por_defecto || "carta";
  }
  aplicarConfiguracionEnUI();
}

function registrarClienteLocalEnMemoria(dirigidoA) {
  if (!estado.config) return;
  const limpio = String(dirigidoA || "").replace(/\s+/g, " ").trim();
  if (!limpio) return;
  const clave = limpio.toLowerCase();
  if (clave === "sin especificar" || clave === "destinatario") return;
  const lista = estado.config.clientes_frecuentes || [];
  if (!lista.some((existente) => existente.toLowerCase() === clave)) {
    lista.push(limpio);
    lista.sort((a, b) => a.localeCompare(b, "es", { sensitivity: "base" }));
    estado.config.clientes_frecuentes = lista;
  }
}

function renderizarFlyoutClientes(filtro = "") {
  const flyout = $("flyout-clientes");
  const clientes = estado.config?.clientes_frecuentes || [];
  const consulta = String(filtro || "").trim().toLowerCase();
  const filtrados = consulta
    ? clientes.filter((c) => c.toLowerCase().includes(consulta))
    : clientes;

  if (filtrados.length === 0) {
    flyout.innerHTML = `<div class="flyout-vacio">${
      clientes.length === 0
        ? "Aún no hay clientes guardados. Se agregarán automáticamente al guardar un PDF."
        : "Sin coincidencias. Puedes usar este nombre nuevo directamente."
    }</div>`;
    return;
  }

  flyout.innerHTML = filtrados
    .map(
      (nombre) =>
        `<button type="button" class="flyout-item" role="option" data-cliente="${escaparHtml(nombre)}">${escaparHtml(nombre)}</button>`
    )
    .join("");

  flyout.querySelectorAll(".flyout-item").forEach((btn) => {
    btn.addEventListener("mousedown", (ev) => {
      ev.preventDefault();
      $("input-dirigido").value = btn.dataset.cliente;
      sincronizarNombreArchivoAuto();
      cerrarFlyoutClientes();
      actualizarVistaPreviaLocal();
    });
  });
}

function abrirFlyoutClientes(mostrarTodos = false) {
  const flyout = $("flyout-clientes");
  renderizarFlyoutClientes(mostrarTodos ? "" : $("input-dirigido").value);
  flyout.hidden = false;
  $("input-dirigido").setAttribute("aria-expanded", "true");
}

function cerrarFlyoutClientes() {
  $("flyout-clientes").hidden = true;
  $("input-dirigido").setAttribute("aria-expanded", "false");
}

function renderizarClientesModal() {
  const ul = $("cfg-lista-clientes");
  if (estado.clientesModalTemporal.length === 0) {
    ul.innerHTML = '<li class="cliente-cfg-vacio">Aún no hay clientes frecuentes.</li>';
    return;
  }
  ul.innerHTML = estado.clientesModalTemporal
    .map(
      (nombre, idx) => `
      <li class="cliente-cfg-item">
        <span>${escaparHtml(nombre)}</span>
        <button type="button" class="btn-quitar-fila" data-quitar-cliente="${idx}" title="Quitar de la lista" aria-label="Quitar ${escaparHtml(nombre)}">×</button>
      </li>`
    )
    .join("");

  ul.querySelectorAll("[data-quitar-cliente]").forEach((btn) => {
    btn.addEventListener("click", () => {
      estado.clientesModalTemporal.splice(Number(btn.dataset.quitarCliente), 1);
      renderizarClientesModal();
    });
  });
}

function agregarClienteModal() {
  const input = $("cfg-nuevo-cliente");
  const limpio = input.value.replace(/\s+/g, " ").trim();
  if (!limpio) return;
  const existe = estado.clientesModalTemporal.some(
    (c) => c.toLowerCase() === limpio.toLowerCase()
  );
  if (!existe) {
    estado.clientesModalTemporal.push(limpio);
    estado.clientesModalTemporal.sort((a, b) => a.localeCompare(b, "es"));
    renderizarClientesModal();
  }
  input.value = "";
  input.focus();
}

function abrirModalConfig() {
  const cfg = estado.config;
  if (!cfg) return;
  $("cfg-ciudad").value = cfg.ciudad_base;
  $("cfg-firmante").value = cfg.nombre_firmante;
  $("cfg-direccion").value = cfg.direccion;
  $("cfg-telefonos").value = cfg.telefonos;
  $("cfg-correo").value = cfg.correo;
  $("cfg-frase").value = cfg.frase_inicial_fija;
  $("cfg-condiciones").value = cfg.nota_condiciones;
  estado.clientesModalTemporal = [...(cfg.clientes_frecuentes || [])];
  renderizarClientesModal();
  $("modal-config").showModal();
}

async function guardarConfig(evento) {
  evento.preventDefault();
  const payload = {
    nombre_negocio: estado.config?.nombre_negocio || "VIDRIERIA CENTRAL",
    ciudad_base: $("cfg-ciudad").value.trim(),
    direccion: $("cfg-direccion").value.trim(),
    telefonos: $("cfg-telefonos").value.trim(),
    correo: $("cfg-correo").value.trim(),
    frase_inicial_fija: $("cfg-frase").value.trim(),
    nota_condiciones: $("cfg-condiciones").value.trim(),
    nombre_firmante: $("cfg-firmante").value.trim(),
    mostrar_firma_por_defecto: true,
    tamano_hoja_por_defecto: estado.config?.tamano_hoja_por_defecto || "carta",
    clientes_frecuentes: estado.clientesModalTemporal,
  };
  const res = await fetch("/api/configuracion-hoja", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    mostrarNotificacion("No se pudieron guardar los datos de la hoja.", true);
    return;
  }
  estado.config = await res.json();
  aplicarConfiguracionEnUI();
  $("modal-config").close();
  mostrarNotificacion("Datos fijos de la hoja actualizados.");
}

/* ==================== TABLA EDITABLE DE RENGLONES ==================== */
function sincronizarTextoResumenUI(texto) {
  const limpio = String(texto || "").trim().replace(/:+$/, "") || "...";
  $("prev-resumen").textContent = limpio;
  const inline = $("texto-resumen-inline");
  if (inline) inline.textContent = limpio;
}

function alternarEditorResumen(abrir = null) {
  const panel = $("editor-resumen-panel");
  const btn = $("btn-editar-resumen");
  if (!panel || !btn) return;
  const debeAbrir = abrir === null ? panel.hidden : Boolean(abrir);
  panel.hidden = !debeAbrir;
  btn.setAttribute("aria-expanded", String(debeAbrir));
  if (debeAbrir) {
    $("input-resumen")?.focus();
  }
}

function renderizarTablaEditor() {
  const tbody = $("tbody-renglones");
  const totalFilas = estado.renglones.length;
  const soloUno = totalFilas <= 1;

  tbody.innerHTML = estado.renglones
    .map(
      (r, idx) => `
      <tr data-idx="${idx}">
        <td>
          <input type="number" class="fluent-input inp-cant" min="0.01" step="any"
                 value="${escaparHtml(r.cantidad)}" aria-label="Cantidad fila ${idx + 1}" />
        </td>
        <td>
          <input type="text" class="fluent-input inp-desc" maxlength="500"
                 placeholder="Ej. Ventanas de 100cm x 120cm"
                 value="${escaparHtml(r.descripcion)}" aria-label="Descripción fila ${idx + 1}" />
        </td>
        <td>
          <div class="input-con-prefijo">
            <span class="prefijo-moneda" aria-hidden="true">$</span>
            <input type="number" class="fluent-input inp-precio" min="0" step="0.01"
                   placeholder="0.00"
                   value="${escaparHtml(r.precio_unitario)}" aria-label="Precio unitario fila ${idx + 1}" />
          </div>
        </td>
        <td class="celda-importe">$0.00</td>
        <td class="col-acciones">
          <div class="acciones-fila">
            <button type="button" class="btn-mover-fila" data-mover-arriba="${idx}"
                    data-tooltip="Subir renglón una posición" aria-label="Subir fila ${idx + 1}" ${idx === 0 ? "disabled" : ""}>↑</button>
            <button type="button" class="btn-mover-fila" data-mover-abajo="${idx}"
                    data-tooltip="Bajar renglón una posición" aria-label="Bajar fila ${idx + 1}" ${idx === totalFilas - 1 ? "disabled" : ""}>↓</button>
            <button type="button" class="btn-quitar-fila" data-quitar="${idx}"
                    data-tooltip="Quitar este concepto" aria-label="Quitar fila ${idx + 1}" ${soloUno ? "disabled" : ""}>×</button>
          </div>
        </td>
      </tr>`
    )
    .join("");

  tbody.querySelectorAll("tr").forEach((tr) => {
    const idx = Number(tr.dataset.idx);
    const inpCant = tr.querySelector(".inp-cant");
    const inpDesc = tr.querySelector(".inp-desc");
    const inpPrecio = tr.querySelector(".inp-precio");
    const btnArriba = tr.querySelector("[data-mover-arriba]");
    const btnAbajo = tr.querySelector("[data-mover-abajo]");
    const btnQuitar = tr.querySelector(".btn-quitar-fila");

    inpCant.addEventListener("input", () => {
      estado.renglones[idx].cantidad = inpCant.value;
      actualizarVistaPreviaLocal();
    });
    inpDesc.addEventListener("input", () => {
      estado.renglones[idx].descripcion = inpDesc.value;
      actualizarVistaPreviaLocal();
    });
    inpPrecio.addEventListener("input", () => {
      estado.renglones[idx].precio_unitario = inpPrecio.value;
      actualizarVistaPreviaLocal();
    });
    inpPrecio.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && idx === estado.renglones.length - 1) {
        ev.preventDefault();
        agregarRenglon();
      }
    });
    btnArriba?.addEventListener("click", () => moverRenglon(idx, -1));
    btnAbajo?.addEventListener("click", () => moverRenglon(idx, 1));
    btnQuitar.addEventListener("click", () => quitarRenglon(idx));
  });

  actualizarVistaPreviaLocal();
}

function moverRenglon(idx, delta) {
  const destino = idx + delta;
  if (destino < 0 || destino >= estado.renglones.length) return;
  const temp = estado.renglones[idx];
  estado.renglones[idx] = estado.renglones[destino];
  estado.renglones[destino] = temp;
  renderizarTablaEditor();
  actualizarEstadoSinGuardar();
}

function agregarRenglon(datosIniciales = null) {
  estado.renglones.push(
    datosIniciales || { cantidad: "1", descripcion: "", precio_unitario: "" }
  );
  renderizarTablaEditor();
  if (!datosIniciales) {
    const filas = $("tbody-renglones").querySelectorAll("tr");
    filas[filas.length - 1]?.querySelector(".inp-desc")?.focus();
  }
}

function quitarRenglon(idx) {
  if (estado.renglones.length <= 1) return;
  estado.renglones.splice(idx, 1);
  renderizarTablaEditor();
}

/* ==================== VISTA PREVIA Y UN SOLO VIAJE AL SERVIDOR ==================== */
function obtenerPayload(estricto = false) {
  const fechaIso = $("input-fecha").value || fechaHoyIso();
  const dirigidoA = $("input-dirigido").value.trim();
  const resumenManual = $("input-resumen").value.trim();
  const prefijo = $("select-prefijo-resumen").value;
  const tamanoHoja = $("select-tamano-hoja").value || "carta";
  const nombreArchivo =
    $("input-nombre-archivo").value.trim() || generarNombrePredeterminado(dirigidoA);

  const renglonesMapeados = estado.renglones.map((r) => {
    const cantNum = Number(r.cantidad);
    const puNum = Number(r.precio_unitario === "" ? 0 : r.precio_unitario);
    return {
      cantidad: estricto ? cantNum : Number.isFinite(cantNum) && cantNum > 0 ? cantNum : 0,
      descripcion: String(r.descripcion || "").trim(),
      precio_unitario: estricto ? puNum : Number.isFinite(puNum) && puNum >= 0 ? puNum : 0,
    };
  });

  if (estricto) {
    if (!dirigidoA) throw new Error("Escribe o selecciona a quién va dirigido el presupuesto.");
    if (estado.renglones.length === 0) throw new Error("Agrega al menos un concepto a la tabla.");
    for (let i = 0; i < renglonesMapeados.length; i += 1) {
      const r = renglonesMapeados[i];
      if (!Number.isFinite(r.cantidad) || r.cantidad <= 0) {
        throw new Error(`La cantidad de la fila ${i + 1} debe ser mayor a 0.`);
      }
      if (!r.descripcion) {
        throw new Error(`Falta la descripción en la fila ${i + 1}.`);
      }
      if (!Number.isFinite(r.precio_unitario) || r.precio_unitario < 0) {
        throw new Error(`El precio unitario de la fila ${i + 1} no es válido.`);
      }
    }
  }

  return {
    id_archivo: estado.idArchivoActual,
    nombre_archivo: nombreArchivo,
    fecha_iso: fechaIso,
    dirigido_a: dirigidoA || "DESTINATARIO",
    // Si el resumen es automático, enviamos "" para que el servidor lo calcule en el mismo viaje
    resumen_cotizacion: estado.resumenEditadoManualmente ? resumenManual : "",
    prefijo_resumen: prefijo,
    resumen_automatico: !estado.resumenEditadoManualmente,
    tamano_hoja: tamanoHoja,
    renglones: renglonesMapeados,
    incluir_firma: true,
    incluir_nombre_firmante: true,
  };
}

function aplicarDensidadHoja() {
  const cantidad = estado.renglones.length;
  const pesoTexto = estado.renglones.reduce((acc, r) => acc + String(r.descripcion || "").length, 0);
  const puntaje = cantidad + pesoTexto / 130;
  const esA3 = $("select-tamano-hoja").value === "a3";

  const hoja = $("hoja-previa");
  const pildora = $("indicador-densidad");
  hoja.classList.remove("densidad-comoda", "densidad-media", "densidad-compacta", "tamano-a3");
  pildora.classList.remove("media", "compacta");

  if (esA3) hoja.classList.add("tamano-a3");

  const umbralComodo = esA3 ? 14 : 5;
  const umbralMedio = esA3 ? 24 : 10;
  const umbralMultipagina = esA3 ? 28 : 16;

  if (puntaje <= umbralComodo) {
    hoja.classList.add("densidad-comoda");
    pildora.textContent = "Ajuste cómodo";
  } else if (puntaje <= umbralMedio) {
    hoja.classList.add("densidad-media");
    pildora.classList.add("media");
    pildora.textContent = "Interlineado ajustado";
  } else {
    hoja.classList.add("densidad-compacta");
    pildora.classList.add("compacta");
    pildora.textContent = cantidad >= umbralMultipagina ? "Multipágina automático" : "Hoja compactada";
  }
}

function actualizarVistaPreviaLocal() {
  mostrarErrorFormulario("");
  const fechaIso = $("input-fecha").value || fechaHoyIso();
  const dirigido = $("input-dirigido").value.trim();
  const resumen = $("input-resumen").value.trim().replace(/:+$/, "");
  $("prev-fecha").textContent = formatearFechaHoja(fechaIso);
  $("prev-dirigido").textContent = (dirigido || "DESTINATARIO").toUpperCase();
  sincronizarTextoResumenUI(resumen);
  $("etiqueta-carpeta-destino").textContent = `Carpeta: Presupuestos/${fechaIso.slice(0, 7)}/`;

  aplicarDensidadHoja();

  const celdasImporte = $("tbody-renglones").querySelectorAll(".celda-importe");
  let subtotal = 0;
  const filasPrev = estado.renglones.map((r, idx) => {
    const cant = Number(r.cantidad);
    const pu = Number(r.precio_unitario === "" ? 0 : r.precio_unitario);
    const valido = Number.isFinite(cant) && cant > 0 && Number.isFinite(pu) && pu >= 0;
    const imp = valido ? Math.round(cant * Math.round(pu * 100)) / 100 : 0;
    const iva = Math.round(imp * 16) / 100;
    const tot = imp + iva;
    subtotal += imp;

    if (celdasImporte[idx]) {
      celdasImporte[idx].textContent = formatearMoneda(imp);
    }

    return `
      <tr>
        <td class="centro">${valido ? escaparHtml(String(cant)) : "—"}</td>
        <td>${escaparHtml(r.descripcion || "—")}</td>
        <td class="num">${formatearMoneda(valido ? pu : 0)}</td>
        <td class="num">${formatearMoneda(imp)}</td>
        <td class="num">${formatearMoneda(iva)}</td>
        <td class="num">${formatearMoneda(tot)}</td>
      </tr>`;
  });

  const ivaTotal = Math.round(subtotal * 16) / 100;
  const totalGeneral = subtotal + ivaTotal;
  if (estado.renglones.length >= 2) {
    filasPrev.push(`
      <tr class="fila-resumen-pdf">
        <td></td>
        <td class="num">TOTAL</td>
        <td></td>
        <td class="num">${formatearMoneda(subtotal)}</td>
        <td class="num">${formatearMoneda(ivaTotal)}</td>
        <td class="num">${formatearMoneda(totalGeneral)}</td>
      </tr>`);
  }

  $("prev-tbody").innerHTML = filasPrev.join("");
  $("res-importe").textContent = formatearMoneda(subtotal);
  $("res-iva").textContent = formatearMoneda(ivaTotal);
  $("res-total").textContent = formatearMoneda(totalGeneral);
  $("prev-total").textContent = formatearMoneda(totalGeneral);

  actualizarEstadoSinGuardar();

  clearTimeout(estado.calculoTimer);
  estado.calculoTimer = setTimeout(sincronizarCalculoServidor, 160);
}

async function sincronizarCalculoServidor() {
  const payload = obtenerPayload(false);
  const hayTexto = payload.renglones.some((r) => r.descripcion.length > 0);
  const hayImporte = payload.renglones.some((r) => r.cantidad > 0 && r.precio_unitario > 0);

  if (!hayTexto && !hayImporte) {
    estado.ultimoCalculado = null;
    $("res-letras").textContent = "cero pesos 00/100 MN";
    $("prev-letras").textContent = "cero pesos 00/100 MN";
    if (!estado.resumenEditadoManualmente) {
      $("input-resumen").value = "";
      sincronizarTextoResumenUI("");
    }
    return null;
  }

  if (estado.calculoAbortController) {
    estado.calculoAbortController.abort();
  }
  const controlador = new AbortController();
  estado.calculoAbortController = controlador;

  try {
    const res = await fetch("/api/cotizador/calcular", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: controlador.signal,
    });
    if (!res.ok) return null;
    const data = await res.json();
    estado.ultimoCalculado = data;

    $("res-importe").textContent = formatearMoneda(Number(data.importe_subtotal));
    $("res-iva").textContent = formatearMoneda(Number(data.iva_total));
    $("res-total").textContent = data.total_formateado;
    $("res-letras").textContent = data.total_en_letras;
    $("prev-total").textContent = data.total_formateado;
    $("prev-letras").textContent = data.total_en_letras;

    if (!estado.resumenEditadoManualmente) {
      const resumenServidor = data.resumen_cotizacion || "";
      $("input-resumen").value = resumenServidor;
      sincronizarTextoResumenUI(resumenServidor);
      if (estado.hayCambiosSinGuardar) {
        guardarRespaldoLocal();
      }
    }
    return data;
  } catch (err) {
    if (err && err.name === "AbortError") return null;
    return null;
  }
}

/* ==================== GUARDAR Y DESCARGAR PDF EN UN SOLO BOTÓN ==================== */
async function dispararDescargaCopiaGuardada(guardado) {
  if (window.pywebview && window.pywebview.api && window.pywebview.api.copiar_a_descargas) {
    await window.pywebview.api.copiar_a_descargas(guardado.id_archivo);
    return;
  }

  const enlace = document.createElement("a");
  enlace.href = `${guardado.url_pdf}&descargar=true`;
  enlace.download = guardado.nombre_pdf;
  document.body.appendChild(enlace);
  enlace.click();
  enlace.remove();
}

async function guardarPresupuesto() {
  let payload;
  try {
    payload = obtenerPayload(true);
  } catch (err) {
    mostrarErrorFormulario(err.message);
    return;
  }

  const btn = $("btn-guardar-pdf");
  btn.disabled = true;
  btn.setAttribute("aria-busy", "true");
  btn.title = "Guardando...";
  try {
    const res = await fetch("/api/presupuestos/guardar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "No se pudo guardar el presupuesto.");
    }
    const guardado = await res.json();
    estado.idArchivoActual = guardado.id_archivo;
    $("input-nombre-archivo").value = guardado.nombre_sin_extension;
    if (!estado.resumenEditadoManualmente && guardado.resumen_cotizacion) {
      $("input-resumen").value = guardado.resumen_cotizacion;
      sincronizarTextoResumenUI(guardado.resumen_cotizacion);
    }
    $("estado-edicion").textContent = `Guardado en ${guardado.carpeta}/${guardado.nombre_pdf}`;

    registrarClienteLocalEnMemoria(payload.dirigido_a);
    marcarEstadoLimpio(true);

    await dispararDescargaCopiaGuardada(guardado);
    mostrarNotificacion(`Guardado y copia descargada: ${guardado.nombre_pdf}`);
  } catch (err) {
    mostrarErrorFormulario(err.message);
  } finally {
    btn.disabled = false;
    btn.removeAttribute("aria-busy");
    btn.title = "Guardar y descargar PDF (Ctrl + S)";
  }
}

/* ==================== MENSAJE FORMATEADO PARA WHATSAPP ==================== */
function construirMensajeWhatsApp(calculado) {
  const cfg = estado.config || {};
  const negocio = (cfg.nombre_negocio || "VIDRIERIA CENTRAL").trim();
  const firmante = (cfg.nombre_firmante || "LIC MARIAN CORONADO CARMONA").trim();
  const telefonos = (cfg.telefonos || "").trim();
  const resumen = (calculado.resumen_cotizacion || "materiales y trabajos solicitados")
    .trim()
    .replace(/:+$/, "");

  const conceptos = (calculado.renglones || []).map((r) => {
    const cantNum = Number(r.cantidad);
    const descLimpia = String(r.descripcion || "").replace(/\s+/g, " ").trim();
    const puTxt = formatearMoneda(Number(r.precio_unitario));
    const impTxt = formatearMoneda(Number(r.importe));
    const detalleUnitario = cantNum !== 1 ? ` (${puTxt} c/u)` : "";
    return `• *${r.cantidad_texto}* × ${descLimpia} — ${impTxt}${detalleUnitario}`;
  });

  const lineas = [
    `*${negocio}*`,
    `_${calculado.fecha_formateada}_`,
    "",
    `Estimado(a) *${calculado.dirigido_a.toUpperCase()}*:`,
    `Le compartimos el presupuesto correspondiente a *${resumen}*:`,
    "",
    ...conceptos,
    "",
    `Subtotal: ${formatearMoneda(Number(calculado.importe_subtotal))}`,
    `IVA (16%): ${formatearMoneda(Number(calculado.iva_total))}`,
    `*Total: ${calculado.total_formateado} MXN*`,
    `_(${calculado.total_en_letras})_`,
    "",
    "Adjuntamos el documento formal en PDF. Quedamos a sus órdenes para cualquier duda o ajuste.",
    `Atentamente, *${firmante}*`,
  ];

  if (telefonos) {
    lineas.push(`Tel. ${telefonos}`);
  }

  return lineas.join("\n");
}

async function copiarTextoPortapapeles(texto) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    try {
      await navigator.clipboard.writeText(texto);
      return;
    } catch {
      // Continuar con método alternativo
    }
  }

  if (window.pywebview && window.pywebview.api && window.pywebview.api.copiar_portapapeles) {
    const ok = await window.pywebview.api.copiar_portapapeles(texto);
    if (ok) return;
  }

  const area = document.createElement("textarea");
  area.value = texto;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.left = "-9999px";
  document.body.appendChild(area);
  area.select();
  const copiado = document.execCommand("copy");
  area.remove();
  if (!copiado) {
    throw new Error("No fue posible acceder al portapapeles.");
  }
}

async function imprimirPresupuesto() {
  let payload;
  try {
    payload = obtenerPayload(true);
  } catch (err) {
    mostrarErrorFormulario(err.message);
    return;
  }

  const btn = $("btn-imprimir-pdf");
  if (btn) {
    btn.disabled = true;
    btn.setAttribute("aria-busy", "true");
    btn.title = "Preparando impresión...";
  }

  try {
    const res = await fetch("/api/cotizador/vista-previa-pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "No se pudo preparar el PDF para imprimir.");
    }

    const blob = await res.blob();
    const urlPdf = URL.createObjectURL(blob);
    const iframe = document.createElement("iframe");
    iframe.setAttribute("aria-hidden", "true");
    iframe.style.position = "fixed";
    iframe.style.width = "0";
    iframe.style.height = "0";
    iframe.style.border = "0";
    iframe.style.right = "0";
    iframe.style.bottom = "0";

    const limpiar = () => {
      try {
        iframe.remove();
      } catch {}
      URL.revokeObjectURL(urlPdf);
    };

    iframe.addEventListener("load", () => {
      try {
        iframe.contentWindow?.focus();
        iframe.contentWindow?.print();
      } catch {
        window.print();
      } finally {
        setTimeout(limpiar, 60000);
      }
    });

    iframe.src = urlPdf;
    document.body.appendChild(iframe);
  } catch (err) {
    mostrarErrorFormulario(err.message || "No se pudo abrir la impresión.");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.removeAttribute("aria-busy");
      btn.title = "Imprimir (Ctrl + P)";
    }
  }
}

async function copiarMensajeWhatsApp() {
  let payload;
  try {
    payload = obtenerPayload(true);
  } catch (err) {
    mostrarErrorFormulario(err.message);
    return;
  }

  const btn = $("btn-copiar-whatsapp");
  btn.disabled = true;
  try {
    const res = await fetch("/api/cotizador/calcular", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error("No se pudo preparar el resumen del presupuesto.");
    const calculado = await res.json();
    estado.ultimoCalculado = calculado;
    if (!estado.resumenEditadoManualmente && calculado.resumen_cotizacion) {
      $("input-resumen").value = calculado.resumen_cotizacion;
      sincronizarTextoResumenUI(calculado.resumen_cotizacion);
    }

    const mensaje = construirMensajeWhatsApp(calculado);
    let copioConPdf = false;
    if (window.pywebview?.api?.copiar_whatsapp_con_pdf) {
      try {
        const resNativo = await window.pywebview.api.copiar_whatsapp_con_pdf(payload, mensaje);
        copioConPdf = Boolean(resNativo && resNativo.ok);
      } catch {
        copioConPdf = false;
      }
    }
    if (!copioConPdf) {
      await copiarTextoPortapapeles(mensaje);
    }

    btn.classList.add("btn-copiado");
    btn.title = copioConPdf ? "PDF y texto copiados" : "Mensaje copiado";
    clearTimeout(estado.whatsappBtnTimer);
    estado.whatsappBtnTimer = setTimeout(() => {
      btn.classList.remove("btn-copiado");
      btn.title = "Copia el PDF y un texto breve al portapapeles para pegarlo en WhatsApp (Ctrl + V)";
    }, 2200);
    mostrarNotificacion(
      copioConPdf
        ? "PDF y texto copiados. Pega con Ctrl + V en WhatsApp."
        : "Mensaje para WhatsApp copiado al portapapeles."
    );
  } catch (err) {
    mostrarErrorFormulario(err.message);
  } finally {
    btn.disabled = false;
  }
}

function limpiarFormulario(solicitarConfirmacion = true) {
  if (
    solicitarConfirmacion &&
    !confirmarDescartarCambios(
      "Tienes cambios sin guardar en el presupuesto actual. ¿Deseas descartarlos y limpiar el formulario?"
    )
  ) {
    return;
  }

  estado.suprimirRegistroCambios = true;
  estado.idArchivoActual = null;
  estado.nombreEditadoManualmente = false;
  estado.resumenEditadoManualmente = false;
  estado.ultimoCalculado = null;
  $("input-fecha").value = fechaHoyIso();
  $("input-dirigido").value = "";
  $("input-nombre-archivo").value = "PRESUP";
  $("input-resumen").value = "";
  $("select-prefijo-resumen").value = "suministro e instalación de";
  $("select-tamano-hoja").value = estado.config?.tamano_hoja_por_defecto || "carta";
  $("estado-edicion").textContent = "Documento nuevo";
  estado.renglones = [{ cantidad: "1", descripcion: "", precio_unitario: "" }];
  estado.suprimirRegistroCambios = false;

  renderizarTablaEditor();
  marcarEstadoLimpio(false);
}

/* ==================== PESTAÑA 2: DESDE PRODUCTO NUEVO ==================== */
async function calcularProducto() {
  const errorEl = $("error-producto");
  errorEl.hidden = true;
  const payload = {
    tipo_producto: $("prod-tipo").value,
    cantidad: Number($("prod-cantidad").value),
    ancho: Number($("prod-ancho").value),
    alto: Number($("prod-alto").value),
    unidad: $("prod-unidad").value,
    modo_precio: $("prod-modo").value,
    precio_base: Number($("prod-precio").value),
    porcentaje_merma: Number($("prod-merma").value || 0),
    detalle_material: $("prod-detalle").value.trim(),
  };

  try {
    const res = await fetch("/api/cotizador/producto-rapido", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Revisa las medidas y el precio ingresados.");
    }
    const data = await res.json();
    $("prod-res-area").textContent = `${Number(data.area_unitaria_m2).toFixed(4)} m²`;
    $("prod-res-unitario").textContent = formatearMoneda(Number(data.precio_unitario_sugerido));
    $("prod-res-importe").textContent = formatearMoneda(Number(data.importe_estimado));
    return data.renglon_sugerido;
  } catch (err) {
    errorEl.textContent = err.message;
    errorEl.hidden = false;
    return null;
  }
}

async function agregarProductoAlPresupuesto() {
  const sugerido = await calcularProducto();
  if (!sugerido) return;
  const primerVacio =
    estado.renglones.length === 1 &&
    !estado.renglones[0].descripcion.trim() &&
    estado.renglones[0].precio_unitario === "";

  const nuevoRenglon = {
    cantidad: String(Number(sugerido.cantidad)),
    descripcion: sugerido.descripcion,
    precio_unitario: String(Number(sugerido.precio_unitario).toFixed(2)),
  };

  if (primerVacio) {
    estado.renglones[0] = nuevoRenglon;
    renderizarTablaEditor();
  } else {
    agregarRenglon(nuevoRenglon);
  }
  cambiarPestana("presupuesto");
  mostrarNotificacion("Concepto agregado al presupuesto actual.");
}

/* ==================== PESTAÑA 3: ARCHIVOS GUARDADOS Y PLANTILLAS ==================== */
async function cargarArchivosGuardados() {
  const lista = $("lista-archivos");
  try {
    const res = await fetch("/api/presupuestos");
    if (!res.ok) throw new Error("No se pudo leer la carpeta Presupuestos/.");
    estado.archivos = await res.json();
    poblarFiltroMeses();
    renderizarListaArchivos();
  } catch (err) {
    lista.innerHTML = `<p class="estado-vacio">${escaparHtml(err.message)}</p>`;
  }
}

function poblarFiltroMeses() {
  const select = $("filtro-mes");
  const valorActual = select.value;
  const meses = [...new Set(estado.archivos.map((a) => a.mes_clave))].sort().reverse();
  select.innerHTML =
    '<option value="">Todos los meses</option>' +
    meses.map((m) => `<option value="${escaparHtml(m)}">${escaparHtml(formatearMesClave(m))}</option>`).join("");
  select.value = meses.includes(valorActual) ? valorActual : "";
}

function renderizarListaArchivos() {
  const contenedor = $("lista-archivos");
  const texto = $("filtro-texto").value.trim().toLowerCase();
  const mesFiltro = $("filtro-mes").value;
  const agrupar = $("filtro-agrupar").value;

  const filtrados = estado.archivos.filter((item) => {
    if (mesFiltro && item.mes_clave !== mesFiltro) return false;
    if (texto) {
      const pajar = `${item.nombre_pdf} ${item.dirigido_a} ${item.resumen_cotizacion}`.toLowerCase();
      if (!pajar.includes(texto)) return false;
    }
    return true;
  });

  if (filtrados.length === 0) {
    contenedor.innerHTML = '<p class="estado-vacio">No hay presupuestos que coincidan con el filtro.</p>';
    return;
  }

  const grupos = new Map();
  filtrados.forEach((item) => {
    let clave = "Todos los archivos";
    if (agrupar === "mes") clave = formatearMesClave(item.mes_clave);
    if (agrupar === "cliente") clave = item.dirigido_a || "Sin especificar";
    if (!grupos.has(clave)) grupos.set(clave, []);
    grupos.get(clave).push(item);
  });

  const html = [];
  grupos.forEach((items, titulo) => {
    html.push(`<div class="grupo-archivos">`);
    if (agrupar !== "todos") {
      html.push(`<h3 class="grupo-archivos-titulo">${escaparHtml(titulo)} (${items.length})</h3>`);
    }
    items.forEach((item) => {
      const seleccionado = estado.archivoSeleccionado?.id_archivo === item.id_archivo;
      html.push(`
        <button type="button" class="tarjeta-archivo ${seleccionado ? "seleccionada" : ""}" data-id="${escaparHtml(item.id_archivo)}">
          <div class="tarjeta-archivo-linea">
            <span class="tarjeta-archivo-nombre">${escaparHtml(item.nombre_sin_extension)}</span>
            <span class="tarjeta-archivo-total">${escaparHtml(item.total || "PDF")}</span>
          </div>
          <span class="tarjeta-archivo-meta">${escaparHtml(item.dirigido_a)} · ${escaparHtml(item.fecha_iso)}</span>
        </button>`);
    });
    html.push(`</div>`);
  });

  contenedor.innerHTML = html.join("");
  contenedor.querySelectorAll(".tarjeta-archivo").forEach((btn) => {
    btn.addEventListener("click", () => {
      const encontrado = estado.archivos.find((a) => a.id_archivo === btn.dataset.id);
      if (encontrado) seleccionarArchivo(encontrado);
    });
  });
}

function seleccionarArchivo(item) {
  estado.archivoSeleccionado = item;
  $("visor-cabecera").hidden = false;
  $("visor-vacio").hidden = true;
  $("visor-iframe").hidden = false;

  $("visor-titulo").textContent = item.nombre_pdf;
  $("visor-meta").textContent = `${item.dirigido_a} · ${item.fecha_iso}${item.total ? ` · ${item.total}` : ""}`;

  $("btn-visor-editar").disabled = !item.editable;
  $("btn-visor-editar").title = item.editable
    ? "Abrir este presupuesto para modificarlo"
    : "Este PDF fue copiado manualmente y no tiene datos editables";

  $("btn-visor-plantilla").disabled = !item.editable;
  $("btn-visor-plantilla").title = item.editable
    ? "Crear un presupuesto nuevo tomando los conceptos de este archivo"
    : "Este PDF fue copiado manualmente y no tiene datos editables";

  $("btn-visor-abrir").href = item.url_pdf;
  $("visor-iframe").src = `${item.url_pdf}&t=${Date.now()}`;
  renderizarListaArchivos();
}

function limpiarVisor() {
  estado.archivoSeleccionado = null;
  $("visor-cabecera").hidden = true;
  $("visor-iframe").hidden = true;
  $("visor-iframe").src = "about:blank";
  $("visor-vacio").hidden = false;
}

function extraerRenglonesDesdeDetalle(data) {
  const lista = (data.renglones || []).map((r) => ({
    cantidad: String(Number(r.cantidad)),
    descripcion: r.descripcion || "",
    precio_unitario: String(Number(r.precio_unitario).toFixed(2)),
  }));
  return lista.length > 0
    ? lista
    : [{ cantidad: "1", descripcion: "", precio_unitario: "" }];
}

async function editarArchivoSeleccionado() {
  const item = estado.archivoSeleccionado;
  if (!item || !item.editable) return;
  if (
    !confirmarDescartarCambios(
      "Tienes cambios sin guardar en el presupuesto actual. ¿Deseas descartarlos y abrir este archivo?"
    )
  ) {
    return;
  }

  try {
    const res = await fetch(`/api/presupuestos/detalle?id=${encodeURIComponent(item.id_archivo)}`);
    if (!res.ok) throw new Error("No se pudieron cargar los datos de este presupuesto.");
    const data = await res.json();

    estado.suprimirRegistroCambios = true;
    estado.idArchivoActual = data.id_archivo;
    estado.nombreEditadoManualmente = true;
    estado.resumenEditadoManualmente = data.resumen_automatico === false;
    $("input-nombre-archivo").value = data.nombre_archivo || item.nombre_sin_extension;
    $("input-fecha").value = data.fecha_iso;
    $("input-dirigido").value = data.dirigido_a || "";
    $("select-prefijo-resumen").value = data.prefijo_resumen ?? "suministro e instalación de";
    $("input-resumen").value = data.resumen_cotizacion || "";
    $("select-tamano-hoja").value = data.tamano_hoja || "carta";
    estado.renglones = extraerRenglonesDesdeDetalle(data);
    $("estado-edicion").textContent = `Editando: ${item.nombre_pdf}`;
    estado.suprimirRegistroCambios = false;

    renderizarTablaEditor();
    marcarEstadoLimpio(true);
    cambiarPestana("presupuesto");
  } catch (err) {
    estado.suprimirRegistroCambios = false;
    mostrarNotificacion(err.message, true);
  }
}

async function trabajarSobrePlantillaSeleccionada() {
  const item = estado.archivoSeleccionado;
  if (!item || !item.editable) return;
  if (
    !confirmarDescartarCambios(
      "Tienes cambios sin guardar en el presupuesto actual. ¿Deseas descartarlos y crear uno nuevo desde esta plantilla?"
    )
  ) {
    return;
  }

  try {
    const res = await fetch(`/api/presupuestos/detalle?id=${encodeURIComponent(item.id_archivo)}`);
    if (!res.ok) throw new Error("No se pudieron cargar los datos de esta plantilla.");
    const data = await res.json();

    estado.suprimirRegistroCambios = true;
    // idArchivoActual en null asegura que al guardar se cree un archivo nuevo sin tocar el original
    estado.idArchivoActual = null;
    estado.nombreEditadoManualmente = false;
    estado.resumenEditadoManualmente = data.resumen_automatico === false;
    $("input-fecha").value = fechaHoyIso();
    $("input-dirigido").value = "";
    $("input-nombre-archivo").value = "PRESUP";
    $("select-prefijo-resumen").value = data.prefijo_resumen ?? "suministro e instalación de";
    $("input-resumen").value = data.resumen_cotizacion || "";
    $("select-tamano-hoja").value = data.tamano_hoja || "carta";
    estado.renglones = extraerRenglonesDesdeDetalle(data);
    $("estado-edicion").textContent = `Nuevo desde plantilla: ${item.nombre_sin_extension}`;
    estado.esDocumentoGuardado = false;
    estado.huellaBaseGuardada = null;
    estado.suprimirRegistroCambios = false;

    renderizarTablaEditor();
    actualizarEstadoSinGuardar();
    cambiarPestana("presupuesto");
    mostrarNotificacion("Plantilla cargada como presupuesto nuevo. Escribe a quién va dirigido.");
  } catch (err) {
    estado.suprimirRegistroCambios = false;
    mostrarNotificacion(err.message, true);
  }
}

function abrirModalRenombrar() {
  const item = estado.archivoSeleccionado;
  if (!item) return;
  $("input-nuevo-nombre").value = item.nombre_sin_extension;
  $("modal-renombrar").showModal();
  $("input-nuevo-nombre").select();
}

async function confirmarRenombrar(evento) {
  evento.preventDefault();
  const item = estado.archivoSeleccionado;
  if (!item) return;
  const nuevoNombre = $("input-nuevo-nombre").value.trim();
  if (!nuevoNombre) return;
  try {
    const res = await fetch("/api/presupuestos/renombrar", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id_archivo: item.id_archivo, nuevo_nombre: nuevoNombre }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "No se pudo cambiar el nombre.");
    }
    const actualizado = await res.json();
    if (estado.idArchivoActual === item.id_archivo) {
      estado.idArchivoActual = actualizado.id_archivo;
      $("input-nombre-archivo").value = actualizado.nombre_sin_extension;
      $("estado-edicion").textContent = `Editando: ${actualizado.nombre_pdf}`;
      if (!estado.hayCambiosSinGuardar) {
        marcarEstadoLimpio(true);
      } else {
        guardarRespaldoLocal();
      }
    }
    $("modal-renombrar").close();
    await cargarArchivosGuardados();
    seleccionarArchivo(actualizado);
    mostrarNotificacion(`Renombrado a ${actualizado.nombre_pdf}`);
  } catch (err) {
    mostrarNotificacion(err.message, true);
  }
}

async function eliminarArchivoSeleccionado() {
  const item = estado.archivoSeleccionado;
  if (!item) return;
  if (!window.confirm(`¿Eliminar "${item.nombre_pdf}" de la carpeta?`)) return;
  try {
    const res = await fetch(`/api/presupuestos?id=${encodeURIComponent(item.id_archivo)}`, {
      method: "DELETE",
    });
    if (!res.ok) throw new Error("No se pudo eliminar el archivo.");
    if (estado.idArchivoActual === item.id_archivo) {
      estado.idArchivoActual = null;
      $("estado-edicion").textContent = "Documento nuevo";
      estado.esDocumentoGuardado = false;
      estado.huellaBaseGuardada = null;
      actualizarEstadoSinGuardar();
    }
    limpiarVisor();
    await cargarArchivosGuardados();
    mostrarNotificacion("Archivo eliminado.");
  } catch (err) {
    mostrarNotificacion(err.message, true);
  }
}

async function abrirCarpetaWindows() {
  const carpeta = estado.archivoSeleccionado?.carpeta || null;
  try {
    await fetch("/api/presupuestos/abrir-carpeta", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ carpeta }),
    });
  } catch {
    mostrarNotificacion("No se pudo abrir la carpeta en el Explorador.", true);
  }
}

/* ==================== VENTANA PERSONALIZADA DE ESCRITORIO ==================== */
function actualizarIconoMaximizar(maximizada) {
  estado.ventanaMaximizada = Boolean(maximizada);
  document.documentElement.classList.toggle("ventana-maximizada", estado.ventanaMaximizada);
  const btn = $("btn-ventana-max");
  const icoMax = $("icono-ventana-max");
  const icoRest = $("icono-ventana-restaurar");
  if (!btn || !icoMax || !icoRest) return;
  icoMax.hidden = estado.ventanaMaximizada;
  icoRest.hidden = !estado.ventanaMaximizada;
  const etiqueta = estado.ventanaMaximizada ? "Restaurar tamaño" : "Maximizar";
  btn.title = etiqueta;
  btn.setAttribute("aria-label", etiqueta);
}

// Expuesto globalmente para recibir cambios de estado desde Python (Aero Snap / barra de tareas)
window.__actualizarEstadoVentana = actualizarIconoMaximizar;

function vincularVentanaEscritorio() {
  window.addEventListener("pywebviewready", async () => {
    document.documentElement.classList.add("modo-escritorio");
    if (window.pywebview?.api?.esta_maximizada) {
      const max = await window.pywebview.api.esta_maximizada();
      actualizarIconoMaximizar(max);
    }
  });

  const zonaArrastre = $("zona-arrastre-titulo");
  if (zonaArrastre) {
    zonaArrastre.addEventListener("mousedown", (ev) => {
      if (ev.button !== 0 || ev.detail > 1) return;
      if (window.pywebview?.api?.iniciar_arrastre_ventana) {
        window.pywebview.api.iniciar_arrastre_ventana();
      }
    });
    zonaArrastre.addEventListener("dblclick", async () => {
      if (window.pywebview?.api?.alternar_maximizar_ventana) {
        const max = await window.pywebview.api.alternar_maximizar_ventana();
        actualizarIconoMaximizar(max);
      }
    });
  }

  document.querySelectorAll("[data-redimension]").forEach((borde) => {
    borde.addEventListener("mousedown", (ev) => {
      if (ev.button !== 0) return;
      if (window.pywebview?.api?.iniciar_redimension_ventana) {
        ev.preventDefault();
        window.pywebview.api.iniciar_redimension_ventana(borde.dataset.redimension);
      }
    });
  });

  $("btn-ventana-min")?.addEventListener("click", () => {
    window.pywebview?.api?.minimizar_ventana?.();
  });

  $("btn-ventana-max")?.addEventListener("click", async () => {
    if (window.pywebview?.api?.alternar_maximizar_ventana) {
      const max = await window.pywebview.api.alternar_maximizar_ventana();
      actualizarIconoMaximizar(max);
    }
  });

  $("btn-ventana-cerrar")?.addEventListener("click", () => {
    guardarRespaldoLocal();
    if (
      estado.hayCambiosSinGuardar &&
      formularioTieneContenidoRelevante() &&
      !window.confirm(
        "Tienes cambios sin guardar (tu borrador quedará respaldado automáticamente para la próxima vez). ¿Deseas cerrar la aplicación?"
      )
    ) {
      return;
    }
    window.pywebview?.api?.cerrar_ventana?.();
  });

  $("btn-visor-abrir")?.addEventListener("click", (ev) => {
    const item = estado.archivoSeleccionado;
    if (item && window.pywebview?.api?.abrir_pdf_sistema) {
      ev.preventDefault();
      window.pywebview.api.abrir_pdf_sistema(item.id_archivo);
    }
  });
}

/* ==================== ZOOM Y CÁMARA EN VISTA PREVIA ==================== */
function aplicarTransformacionZoom() {
  const hoja = $("hoja-previa");
  const marco = $("marco-hoja");
  const btnMenos = $("btn-zoom-menos");
  const btnMas = $("btn-zoom-mas");
  const btnValor = $("btn-zoom-reset");
  if (!hoja || !marco) return;

  const zoom = Math.max(1, Math.min(3, Number(estado.zoom) || 1));
  estado.zoom = zoom;

  if (zoom <= 1) {
    estado.panX = 0;
    estado.panY = 0;
    hoja.style.transform = "";
    marco.classList.remove("con-zoom");
  } else {
    const maxPanX = (hoja.offsetWidth * (zoom - 1)) / 2;
    const maxPanY = (hoja.offsetHeight * (zoom - 1)) / 2;
    estado.panX = Math.max(-maxPanX, Math.min(maxPanX, estado.panX));
    estado.panY = Math.max(-maxPanY, Math.min(maxPanY, estado.panY));
    hoja.style.transform = `translate(${estado.panX.toFixed(1)}px, ${estado.panY.toFixed(1)}px) scale(${zoom.toFixed(2)})`;
    marco.classList.add("con-zoom");
  }

  if (btnValor) btnValor.textContent = `${Math.round(zoom * 100)}%`;
  if (btnMenos) btnMenos.disabled = zoom <= 1;
  if (btnMas) btnMas.disabled = zoom >= 3;
}

function cambiarZoom(nuevoZoom) {
  const limitado = Math.max(1, Math.min(3, Math.round(nuevoZoom * 100) / 100));
  estado.zoom = limitado;
  aplicarTransformacionZoom();
}

function vincularZoomVistaPrevia() {
  const marco = $("marco-hoja");
  const hoja = $("hoja-previa");
  if (!marco || !hoja) return;

  $("btn-zoom-menos")?.addEventListener("click", () => cambiarZoom(estado.zoom - 0.25));
  $("btn-zoom-mas")?.addEventListener("click", () => cambiarZoom(estado.zoom + 0.25));
  $("btn-zoom-reset")?.addEventListener("click", () => cambiarZoom(1));

  marco.addEventListener(
    "wheel",
    (ev) => {
      ev.preventDefault();
      const paso = ev.deltaY < 0 ? 0.15 : -0.15;
      cambiarZoom(estado.zoom + paso);
      if (estado.zoom > 1) {
        const rect = marco.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0) {
          const rx = Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width));
          const ry = Math.max(0, Math.min(1, (ev.clientY - rect.top) / rect.height));
          const maxPanX = (hoja.offsetWidth * (estado.zoom - 1)) / 2;
          const maxPanY = (hoja.offsetHeight * (estado.zoom - 1)) / 2;
          estado.panX = (0.5 - rx) * 2 * maxPanX;
          estado.panY = (0.5 - ry) * 2 * maxPanY;
          aplicarTransformacionZoom();
        }
      }
    },
    { passive: false }
  );

  // Mover la cámara con el mouse; al salir se conserva el último encuadre
  marco.addEventListener("mousemove", (ev) => {
    if (estado.zoom <= 1) return;
    const rect = marco.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    const rx = Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width));
    const ry = Math.max(0, Math.min(1, (ev.clientY - rect.top) / rect.height));
    const maxPanX = (hoja.offsetWidth * (estado.zoom - 1)) / 2;
    const maxPanY = (hoja.offsetHeight * (estado.zoom - 1)) / 2;
    estado.panX = (0.5 - rx) * 2 * maxPanX;
    estado.panY = (0.5 - ry) * 2 * maxPanY;
    aplicarTransformacionZoom();
  });

  aplicarTransformacionZoom();
}

/* ==================== TOOLTIPS DE AYUDA TRAS 5 SEGUNDOS ==================== */
function ocultarTooltipAyuda() {
  clearTimeout(estado.tooltipTimer);
  estado.tooltipTimer = null;
  estado.tooltipObjetivo = null;
  const tip = $("tooltip-ayuda");
  if (tip) tip.hidden = true;
}

function posicionarTooltipAyuda(objetivo, tip) {
  const rect = objetivo.getBoundingClientRect();
  const margen = 10;
  tip.hidden = false;
  const tipRect = tip.getBoundingClientRect();

  let left = rect.left + rect.width / 2 - tipRect.width / 2;
  left = Math.max(margen, Math.min(window.innerWidth - tipRect.width - margen, left));

  let top = rect.bottom + 8;
  if (top + tipRect.height > window.innerHeight - margen) {
    top = rect.top - tipRect.height - 8;
  }
  top = Math.max(margen, top);

  tip.style.left = `${Math.round(left)}px`;
  tip.style.top = `${Math.round(top)}px`;
}

function iniciarTooltipsRetardados() {
  // Convertir title nativo a data-tooltip para evitar el aviso instantáneo
  const migrarTitles = (raiz) => {
    raiz.querySelectorAll?.("[title]").forEach((el) => {
      const texto = el.getAttribute("title");
      if (texto && !el.hasAttribute("data-tooltip")) {
        el.setAttribute("data-tooltip", texto);
      }
      el.removeAttribute("title");
    });
  };
  migrarTitles(document);

  document.addEventListener("mouseover", (ev) => {
    const target = ev.target?.closest?.("[data-tooltip], [title]");
    if (!target) return;
    if (target.hasAttribute("title")) {
      const texto = target.getAttribute("title");
      if (texto && !target.hasAttribute("data-tooltip")) {
        target.setAttribute("data-tooltip", texto);
      }
      target.removeAttribute("title");
    }
    const mensaje = target.getAttribute("data-tooltip");
    if (!mensaje || target === estado.tooltipObjetivo) return;

    ocultarTooltipAyuda();
    estado.tooltipObjetivo = target;
    estado.tooltipTimer = setTimeout(() => {
      const tip = $("tooltip-ayuda");
      if (!tip || estado.tooltipObjetivo !== target) return;
      tip.textContent = mensaje;
      posicionarTooltipAyuda(target, tip);
    }, 5000);
  });

  document.addEventListener("mouseout", (ev) => {
    if (!estado.tooltipObjetivo) return;
    const destino = ev.relatedTarget;
    if (destino && estado.tooltipObjetivo.contains?.(destino)) return;
    ocultarTooltipAyuda();
  });

  ["mousedown", "click", "keydown", "wheel"].forEach((nombreEvento) => {
    document.addEventListener(nombreEvento, ocultarTooltipAyuda, { passive: true });
  });
  window.addEventListener("scroll", ocultarTooltipAyuda, { passive: true });
}

/* ==================== INICIALIZACIÓN Y ATAJOS ==================== */
function vincularEventos() {
  vincularVentanaEscritorio();
  vincularZoomVistaPrevia();
  iniciarTooltipsRetardados();

  // Atajos globales Ctrl + S (guardar) y Ctrl + P (imprimir)
  document.addEventListener("keydown", (ev) => {
    if ((ev.ctrlKey || ev.metaKey) && !ev.altKey) {
      const tecla = (ev.key || "").toLowerCase();
      if (tecla === "s") {
        ev.preventDefault();
        if ($("modal-config")?.open || $("modal-renombrar")?.open) return;
        if (!$("btn-guardar-pdf").disabled) {
          guardarPresupuesto();
        }
      } else if (tecla === "p") {
        ev.preventDefault();
        if ($("modal-config")?.open || $("modal-renombrar")?.open) return;
        if (!$("btn-imprimir-pdf").disabled) {
          imprimirPresupuesto();
        }
      }
    }
  });

  // Protección adicional contra cierre accidental de pestaña en navegador web
  window.addEventListener("beforeunload", (ev) => {
    guardarRespaldoLocal();
    if (!esModoEscritorio() && estado.hayCambiosSinGuardar && formularioTieneContenidoRelevante()) {
      ev.preventDefault();
      ev.returnValue = "";
    }
  });

  window.addEventListener("pagehide", guardarRespaldoLocal);

  document.querySelectorAll(".pestana").forEach((btn) => {
    btn.addEventListener("click", () => cambiarPestana(btn.dataset.tab));
  });

  $("btn-hoy").addEventListener("click", () => {
    $("input-fecha").value = fechaHoyIso();
    actualizarVistaPreviaLocal();
  });

  const inpDirigido = $("input-dirigido");
  inpDirigido.addEventListener("input", () => {
    sincronizarNombreArchivoAuto();
    abrirFlyoutClientes(false);
    actualizarVistaPreviaLocal();
  });
  inpDirigido.addEventListener("focus", () => abrirFlyoutClientes(true));
  inpDirigido.addEventListener("blur", () => {
    setTimeout(cerrarFlyoutClientes, 140);
  });
  $("btn-lista-clientes").addEventListener("click", () => {
    if ($("flyout-clientes").hidden) {
      abrirFlyoutClientes(true);
      inpDirigido.focus();
    } else {
      cerrarFlyoutClientes();
    }
  });

  $("input-nombre-archivo").addEventListener("input", () => {
    estado.nombreEditadoManualmente = true;
    actualizarEstadoSinGuardar();
  });
  $("btn-nombre-auto").addEventListener("click", () => {
    estado.nombreEditadoManualmente = false;
    sincronizarNombreArchivoAuto();
    actualizarEstadoSinGuardar();
  });

  // Editor colapsable del párrafo de presentación (botón de lapicito)
  $("btn-editar-resumen").addEventListener("click", () => alternarEditorResumen(null));
  $("btn-cerrar-editor-resumen").addEventListener("click", () => alternarEditorResumen(false));

  // Cambiar prefijo vuelve al resumen automático y actualiza todo en un solo viaje
  $("select-prefijo-resumen").addEventListener("change", () => {
    estado.resumenEditadoManualmente = false;
    actualizarVistaPreviaLocal();
  });
  $("input-resumen").addEventListener("input", () => {
    const vacio = $("input-resumen").value.trim() === "";
    estado.resumenEditadoManualmente = !vacio;
    actualizarVistaPreviaLocal();
  });

  $("input-fecha").addEventListener("input", actualizarVistaPreviaLocal);
  $("select-tamano-hoja").addEventListener("change", actualizarVistaPreviaLocal);

  $("btn-agregar-renglon").addEventListener("click", () => agregarRenglon());
  $("btn-nuevo").addEventListener("click", () => limpiarFormulario(true));
  $("btn-guardar-pdf").addEventListener("click", guardarPresupuesto);
  $("btn-imprimir-pdf").addEventListener("click", imprimirPresupuesto);
  $("btn-copiar-whatsapp").addEventListener("click", copiarMensajeWhatsApp);

  $("prod-modo").addEventListener("change", () => {
    $("etiqueta-prod-precio").textContent =
      $("prod-modo").value === "por_m2" ? "Precio por m² ($)" : "Precio por pieza ($)";
  });
  $("btn-prod-calcular").addEventListener("click", calcularProducto);
  $("btn-prod-agregar").addEventListener("click", agregarProductoAlPresupuesto);

  $("filtro-texto").addEventListener("input", renderizarListaArchivos);
  $("filtro-mes").addEventListener("change", renderizarListaArchivos);
  $("filtro-agrupar").addEventListener("change", renderizarListaArchivos);
  $("btn-actualizar-archivos").addEventListener("click", cargarArchivosGuardados);
  $("btn-abrir-carpeta").addEventListener("click", abrirCarpetaWindows);

  $("btn-visor-editar").addEventListener("click", editarArchivoSeleccionado);
  $("btn-visor-plantilla").addEventListener("click", trabajarSobrePlantillaSeleccionada);
  $("btn-visor-renombrar").addEventListener("click", abrirModalRenombrar);
  $("btn-visor-eliminar").addEventListener("click", eliminarArchivoSeleccionado);

  $("btn-abrir-config").addEventListener("click", abrirModalConfig);
  $("btn-cfg-agregar-cliente").addEventListener("click", agregarClienteModal);
  $("cfg-nuevo-cliente").addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") {
      ev.preventDefault();
      agregarClienteModal();
    }
  });
  $("form-config").addEventListener("submit", guardarConfig);
  $("form-renombrar").addEventListener("submit", confirmarRenombrar);

  document.querySelectorAll("[data-cerrar-modal]").forEach((btn) => {
    btn.addEventListener("click", () => $(btn.dataset.cerrarModal).close());
  });
}

async function iniciar() {
  estado.suprimirRegistroCambios = true;
  $("input-fecha").value = fechaHoyIso();
  $("input-nombre-archivo").value = "PRESUP";
  // Lanzar petición de configuración en paralelo mientras se arma la interfaz
  const promesaConfig = cargarConfiguracion(true);
  vincularEventos();
  renderizarTablaEditor();

  try {
    await promesaConfig;
  } catch (err) {
    mostrarNotificacion(err.message, true);
  }

  const borradorRecuperado = restaurarRespaldoLocalSiExiste();
  if (borradorRecuperado) {
    mostrarNotificacion("Se recuperó automáticamente tu borrador sin guardar.");
  } else {
    estado.suprimirRegistroCambios = false;
    estado.esDocumentoGuardado = false;
    estado.huellaBaseGuardada = obtenerHuellaFormulario();
    estado.hayCambiosSinGuardar = false;
    actualizarIndicadoresVentana();
  }
}

document.addEventListener("DOMContentLoaded", iniciar);
