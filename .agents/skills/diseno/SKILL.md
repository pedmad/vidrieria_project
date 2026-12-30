---
name: diseno
description: >-
  Especialista en diseño UI/UX con Fluent Design (tema claro) para Vidriería
  Central. Úsalo cuando el usuario pida diseñar pantallas, componentes,
  estilos, barra de título personalizada (estilo Discord en Tauri) o adaptar
  la interfaz entre PC, web y móvil.
---

# Diseño UI/UX — Fluent Design

Diseña interfaces para Vidriería Central usando **Fluent Design (tema claro)**: paneles acrílicos, bordes muy discretos, profundidad suave, foco accesible y animaciones rápidas.

> Referencia completa de tokens, escalas, componentes y CSS base: [fluent-design.md](./references/fluent-design.md)

## Reglas visuales clave (Fluent Design)
- **Colores:** un solo azul principal (`#0078d4`, hover `#106ebe`) sin degradados. Amarillo (`#ffb900`), rojo (`#e81123`) y verde (`#00cc6a`) solo para estados (alerta, error, éxito), nunca como adorno.
- **Superficies y texto:** fondo de página `#f3f2f1`, tarjetas acrílicas `rgba(255,255,255,0.70)` con `backdrop-filter: blur(20px)`, diálogos en `#ffffff`. Texto principal `#201f1e` (nunca negro puro `#000`), secundario `#605e5c`, borde `#d1d1d1`.
- **Tipografía:** `Segoe UI Variable` (respaldo: `-apple-system, 'Segoe UI', system-ui, sans-serif`), pesos `400` y `600` (jerarquía por tamaño y espacio, no por negritas excesivas).
- **Radios y rejilla:** base de `4px`. Radios contenidos: `2px` en botones e inputs, `8px` en tarjetas y menús, `999px` solo en píldoras.
- **Foco y movimiento:** anillo de foco obligatorio de `2px` en `#0078d4` con `2px` de separación (`outline-offset: 2px`). Animaciones entre `150ms` y `250ms` (nunca más largas), respetando `prefers-reduced-motion`.

## Reglas del proyecto (PC, Web y Móvil)
- **Un solo frontend:** adaptable a escritorio (máx. `1200px`), web y celular sin desbordamiento horizontal.
- **Ventana custom en PC (Tauri):** barra de título propia (logo, título, botones minimizar/maximizar/cerrar y zona arrastrable), ocultando los botones de ventana cuando corre en navegador web.
- **Prioridad operativa:** captura rápida de medidas, desglose claro de cotización y exportación a PDF sin pasos extra.
- **Contrato de trabajo:** implementa solo el alcance pedido, reutiliza componentes existentes, incluye estados (`cargando`, `vacío`, `error`, `deshabilitado`) y no inventes datos de negocio.
