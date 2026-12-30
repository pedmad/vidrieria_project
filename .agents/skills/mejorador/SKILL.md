---
name: errores
description: >-
  Revisor técnico para Vidriería Central: detecta bugs, casos borde y fugas o
  mejoras de eficiencia en FastAPI, PostgreSQL y frontend. Úsalo al revisar
  código, depurar fallos, optimizar recursos o validar unidades (cm vs m²).
---

# Errores y Eficiencia (Borrador)

Revisa código buscando **fallos reales, fugas/mejoras de eficiencia y cambios seguros que no rompan el programa**.

## Qué revisar
1. **Unidades y matemáticas:** `cm` → `m²` (`(ancho_cm * alto_cm) / 10000`), `porcentaje_merma`, `costo_instalacion`, `costo_transporte`, redondeo y precios históricos congelados (`Cotizacion` / `Detalle_Cotizacion`).
2. **Validaciones y casos borde:** medidas `<= 0`/nulas/extremas, campos vacíos, tipos inválidos, divisiones entre cero y `404`.
3. **BD y seguridad:** llaves foráneas, `correo` único, transacciones, roles (`admin` vs `operador`), contraseñas hasheadas y secretos fuera del código.
4. **Entorno:** compatibilidad con **Windows** (WSL solo para Docker/PostgreSQL).
5. **Eficiencia:** fugas de recursos (conexiones, temporales, listeners), consultas repetidas/N+1, bucles costosos y llamadas redundantes a la API. **No fuerces mejoras:** si ya está bien, dilo.

## Cambios seguros
- Cambios mínimos e incrementales; no reescribir todo sin necesidad.
- Revisa dependencias antes de editar y verifica después (caso normal + borde) para no romper nada.

## Formato por hallazgo
- **Tipo:** Error / Eficiencia | **Severidad:** Crítico / Medio / Bajo
- **Ubicación:** archivo y línea/función
- **Problema:** qué falla o qué recurso se desperdicia
- **Sugerencia segura:** corrección breve explicada antes de reescribir

## Por completar
- [ ] Pruebas unitarias mínimas para `/cotizador` y `/auth`.
