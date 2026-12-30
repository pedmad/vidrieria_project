# Fluent Design — Referencia de Estilo (Tema Claro)

> Luz, profundidad, movimiento, material y escala en un solo lenguaje multiplataforma.

Fluent no es plano: se construye con paneles acrílicos, radios muy pequeños y una capa ligera de profundidad. Un solo azul principal (`#0078d4`) lleva la identidad; amarillo, rojo y verde aparecen únicamente como estados.

---

## Colores

| Nombre | Valor | Token | Uso |
|---|---|---|---|
| Fluent Blue | `#0078d4` | `--color-fluent-blue` | Acciones principales, enlaces y anillos de foco (nunca en degradado). |
| Deep Blue | `#106ebe` | `--color-deep-blue` | Estados hover y presionado. |
| Acrylic White | `rgba(255,255,255,0.70)` | `--color-acrylic` | Relleno de tarjetas y paneles (siempre con `blur(20px)`). |
| Caution Yellow | `#ffb900` | `--color-caution` | Advertencias y estados de atención (solo iconos y badges). |
| Error Red | `#e81123` | `--color-error` | Errores y acciones destructivas. |
| Success Green | `#00cc6a` | `--color-success` | Éxito y completado (checks y barras de estado). |

**Referencia rápida:**
- Texto: `#201f1e` (nunca negro puro)
- Texto secundario: `#605e5c`
- Fondo de página: `#f3f2f1`
- Tarjeta: `rgba(255,255,255,0.70)`
- Primario: `#0078d4`
- Borde: `#d1d1d1`

---

## Superficies y Elevación

| Nivel | Nombre | Valor | Propósito |
|---|---|---|---|
| 0 | Página | `#f3f2f1` | Fondo base de la pantalla |
| 1 | Acrílico | `rgba(255,255,255,0.70)` | Tarjetas y paneles |
| 2 | Blanco sólido | `#ffffff` | Modales, menús y diálogos |

- **Tarjeta:** `0 2px 4px rgba(0,0,0,0.04), 0 8px 16px rgba(0,0,0,0.08)`
- **Tarjeta hover:** `0 4px 8px rgba(0,0,0,0.06), 0 16px 32px rgba(0,0,0,0.14)`
- **Anillo de foco:** `0 0 0 2px #ffffff, 0 0 0 4px #0078d4`

---

## Tipografía

- **Fuente:** `'Segoe UI Variable', ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`
- **Pesos:** `400`, `600`, `700` (priorizar `400` y `600`).

| Rol | Peso | Tamaño | Interlineado | Espaciado | Token |
|---|---|---|---|---|---|
| display | 600 | 68px | 1.1 | -0.01em | `--text-display` |
| heading-lg | 600 | 40px | 1.15 | — | `--text-heading-lg` |
| heading | 600 | 28px | 1.2 | — | `--text-heading` |
| subheading | 600 | 20px | 1.35 | — | `--text-subheading` |
| body-lg | 400 | 16px | 1.55 | — | `--text-body-lg` |
| body | 400 | 14px | 1.55 | — | `--text-body` |
| label | 600 | 12px | 1.4 | 0.02em | `--text-label` |

---

## Espaciado, Radios y Layout

- **Unidad base:** `4px` (`4, 8, 12, 16, 24, 32, 48, 64, 96`)
- **Ancho máximo:** `1200px` (12 columnas, `24px` padding)
- **Separación de secciones:** `96px` | **Padding de tarjeta:** `24px` | **Gap entre elementos:** `12px`
- **Pantallas de configuración:** barra lateral de `280px` + formulario de una columna máximo `640px`.
- **Radios:** tarjetas `8px`, botones `2px`, inputs `2px`, píldoras `999px`.
- **Iconos:** trazo de `1.5px`; sin fotos realistas ni ilustraciones decorativas.

---

## Componentes base

1. **Fluent Button (acción principal):** relleno `#0078d4`, texto blanco, radio `2px`, borde `1px` mismo tono, `14px` peso `600`, padding `10px 24px`, sombra `0 2px 4px` azul 30%. Hover: `#106ebe`, sube `2px`, sombra `0 4px 8px` 40%. Active: `scale(0.97)` sin sombra. Foco: anillo `2px` azul con offset `2px`. `150ms ease-out`.
2. **Acrylic Card (contenido / paneles):** blanco 70%, `blur(20px)`, borde `1px rgba(255,255,255,0.3)`, radio `8px`, padding `24px`, doble sombra. Icono opcional en bloque cuadrado de `48px` azul con radio `8px`. Hover: blanco 85%, borde 50%, sube `4px`, sombra `16px 32px`. `200ms ease-out`.
3. **Fluent Input (formularios / búsqueda):** fondo `#ffffff`, borde `1px #d1d1d1`, radio `2px`, padding `8px 12px`, texto `14px`. Línea inferior reservada (`1px`); en foco pasa a azul `#0078d4` con `2px` y anillo de foco sin cambiar el tamaño de la caja.
4. **Acrylic Flyout (menús / desplegables):** blanco 85%, `blur(30px)`, borde `1px rgba(255,255,255,0.4)`, radio `8px`, padding `8px`, sombra `0 8px 24px rgba(0,0,0,0.12)`. Ítems de `36px` de alto, radio `4px`; hover con blanco 50% y barra izquierda de `3px` en `#0078d4`.

---

## Sí y No

| Sí | No |
|---|---|
| Un solo azul principal; los demás colores son solo estados | No usar radios grandes (se pierde la nitidez Fluent) |
| Radios contenidos (`2px` botones/inputs, `8px` tarjetas) | Nunca usar amarillo, rojo o verde como decoración |
| Anillo de foco `2px` con offset en todo elemento interactivo | No omitir el anillo de foco |
| Paneles acrílicos siempre con `blur` y borde suave | No usar paneles acrílicos sin `blur` |
| Movimiento de `150ms` a `250ms` | No usar animaciones mayores a `250ms` |
| Todo alineado a rejilla de `4px` | Nunca usar texto negro puro (`#000`); usar `#201f1e` |

---

## CSS Base (Quick Start)

```css
:root {
  /* Colores */
  --color-fluent-blue: #0078d4;
  --color-deep-blue: #106ebe;
  --color-fluent-darker: #005a9e;
  --color-acrylic: rgba(255, 255, 255, 0.70);
  --color-caution: #ffb900;
  --color-error: #e81123;
  --color-success: #00cc6a;
  --color-text: #201f1e;
  --color-muted: #605e5c;
  --color-border: #d1d1d1;

  /* Tipografía */
  --font-sans: 'Segoe UI Variable', ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  --text-display: 68px;
  --leading-display: 1.1;
  --tracking-display: -0.01em;
  --text-heading-lg: 40px;
  --leading-heading-lg: 1.15;
  --text-heading: 28px;
  --leading-heading: 1.2;
  --text-subheading: 20px;
  --leading-subheading: 1.35;
  --text-body-lg: 16px;
  --leading-body-lg: 1.55;
  --text-body: 14px;
  --leading-body: 1.55;
  --text-label: 12px;
  --leading-label: 1.4;
  --tracking-label: 0.02em;
  --font-weight-regular: 400;
  --font-weight-semibold: 600;
  --font-weight-bold: 700;

  /* Espaciado */
  --spacing-unit: 4px;
  --spacing-4: 4px;
  --spacing-8: 8px;
  --spacing-12: 12px;
  --spacing-16: 16px;
  --spacing-24: 24px;
  --spacing-32: 32px;
  --spacing-48: 48px;
  --spacing-64: 64px;
  --spacing-96: 96px;

  /* Layout y radios */
  --page-max-width: 1200px;
  --section-gap: 96px;
  --card-padding: 24px;
  --element-gap: 12px;
  --radius-cards: 8px;
  --radius-buttons: 2px;
  --radius-inputs: 2px;
  --radius-pills: 999px;

  /* Superficies */
  --surface-page: #f3f2f1;
  --surface-acrylic: rgba(255, 255, 255, 0.70);
  --surface-solid-white: #ffffff;
}

/* Efecto acrílico */
.fluent-acrylic {
  background: rgba(255, 255, 255, 0.70);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
}

/* Borde Reveal (versión ligera) */
.fluent-reveal {
  position: relative;
  overflow: hidden;
}

.fluent-reveal::before {
  content: "";
  position: absolute;
  inset: 0;
  border: 1px solid transparent;
  border-radius: inherit;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.1) 0%, transparent 100%) border-box;
  -webkit-mask: linear-gradient(#fff 0 0) padding-box, linear-gradient(#fff 0 0);
  mask: linear-gradient(#fff 0 0) padding-box, linear-gradient(#fff 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
}

/* Sombras y movimiento (150ms-250ms) */
.fluent-shadow {
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.04), 0 8px 16px rgba(0, 0, 0, 0.08);
}

.fluent-shadow-hover {
  box-shadow: 0 4px 8px rgba(0, 0, 0, 0.06), 0 16px 32px rgba(0, 0, 0, 0.14);
}

.fluent-hover-lift {
  transition: transform 200ms ease-out;
}

.fluent-hover-lift:hover {
  transform: translateY(-2px);
}

.fluent-focus:focus-visible {
  outline: 2px solid var(--color-fluent-blue);
  outline-offset: 2px;
}
```
