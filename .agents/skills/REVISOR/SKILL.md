---
name: REVISOR
description: >-
  Revisor de duplicados y rastros de IA para Vidriería Central: detecta código,
  lógica, componentes, consultas y archivos repetidos, y revisa señales de
  código generado por IA en estructura, código, diseño, textos y Git. Úsalo al
  limpiar, ordenar o revisar el origen y calidad del proyecto.
---

# Revisor de Duplicados y Rastros de IA (Borrador)

Revisa el proyecto con dos objetivos: **quitar cosas repetidas innecesarias** y **detectar rastros de código hecho por IA** (Cursor, v0, Bolt, Lovable, Copilot o LLMs).

## 1. Cosas duplicadas
- **Lógica:** fórmulas de área, merma o totales repetidas en endpoints o frontend (deben vivir en `/cotizador`).
- **Código y pantallas:** funciones, validaciones Pydantic, `try/except` o componentes repetidos entre web, PC y móvil.
- **Base de datos:** consultas repetidas o datos guardados dos veces sin motivo (**sí** se permite congelar precios históricos en `Cotizacion` y `Detalle_Cotizacion`).
- **Proyecto:** copias viejas, imports sin usar, dependencias sobrantes y documentos contradictorios.
- **Reglas:** no juntar código por juntar (si solo se repite 2 veces y se entiende mejor separado, déjalo). Pide confirmación antes de borrar archivos o hacer cambios grandes.

## 2. Rastros de IA
Evalúa 5 áreas con **puntuación de sospecha (0% a 100%)**:
1. **Estructura del proyecto:** carpetas o configuraciones de fábrica sin personalizar, archivos sobrantes, dependencias instaladas que nunca se usan o configuraciones contradictorias.
2. **Código fuente:** comentarios que explican cosas obvias o pendientes vacíos (`// TODO: implementar`), nombres genéricos (`handleData`, `processItem`) sin palabras del negocio, bloques `try/catch` que solo imprimen en consola sin manejar el fallo, y cambios raros de estilo entre archivos.
3. **Diseño y pantallas:**
   - Diseños genéricos y predecibles (tarjetas idénticas, gradientes típicos, textos de relleno como `"Acme Corp"` o `"John Doe"`), fallos en móvil o pantallas vacías olvidadas.
   - **Controles repetidos en la misma vista:** por ejemplo, el mismo numerador/paginador (`1–10`) arriba y otra vez abajo, o botones/etiquetas que repiten la misma acción o dato sin necesidad.
   - **Instrucciones del prompt filtradas a la pantalla:** textos literales que describen lo que se pidió al programar en lugar de un texto real de la app (ej. `"Botón todo en blanco"`, `"Botón todo chico"`, `"Sección nueva"`, `"Versión final"` o notas para el programador).
4. **Textos y contenido:** tono robótico, listas demasiado simétricas o palabras cliché de IA (*"revoluciona"*, *"potencia"*, *"integral"*, *"sin fisuras"*).
5. **Historial de Git:** mensajes de commit genéricos/automáticos o miles de líneas subidas de golpe en un solo commit inicial.

## Formato de salida
- **Para duplicados:** qué y dónde (`archivo:línea`) → qué hacer (`juntar en ...` o `dejar así`).
- **Para rastros de IA:**
  1. **Veredicto general:** porcentaje estimado y nivel de confianza.
  2. **Tabla por área:** las 5 áreas con puntuación (0–100%) y hallazgo principal.
  3. **Pruebas exactas:** al menos 3 fragmentos de código, rutas o elementos visuales.
  4. **Recomendaciones:** qué conviene arreglar primero por seguridad, mantenimiento o escalabilidad.
