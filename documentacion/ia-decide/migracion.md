# Paso del flujo «nuevo» al flujo «agente»

Registro del cambio de arquitectura del tutor en `produccion-enero`. Diseño en `decision.md`; trabajo y resultados en `tareas.md`.

## Respaldo del estado anterior (23/12/2026)

| Qué | Dónde |
|---|---|
| Rama de respaldo | `respaldo/produccion-enero-2026-12-23` (en GitHub) |
| Commit respaldado | `3902c7b` («Probar auto-deploy»), sobre `b0a4f29` (merge del PR #78) |
| Qué contiene | El flujo «nuevo» que estaba desplegado en Render (servicio `pluma-academica`) ese día: ENTENDER + tabla de políticas + juez + revisión por tema (T59–T96, TASK-64) |

Esa rama no se toca: sirve para comparar y para volver al código exacto de ese día.

## Qué cambia al entrar el flujo agente

- El código del agente entra a `produccion-enero`, pero **producción sigue con el flujo nuevo** mientras Render tenga `PLUMA_FLUJO=nuevo` (o la variable sin definir: el valor por defecto es `nuevo`).
- Cambios que sí afectan al flujo nuevo:
  - `revision._es_texto`: si se pidió revisar y el mensaje es solo el texto (sin «corrige…» delante), un texto de 40 caracteres o más ya cuenta como texto. Antes hacían falta 200.
  - `proveedor_openai`: ahora entiende los resultados de herramientas. Solo se usa cuando hay herramientas.
- El resto solo corre con `PLUMA_FLUJO=agente`: `agente.py` y la clave `agente_revisar` en `flujo.fluir`.

## Cómo se activa

1. En Render, servicio `pluma-academica` → **Environment**: `PLUMA_FLUJO=agente`.
2. Guardar. Render reinicia el servicio y no hace falta otro despliegue.
3. Comprobar en **Logs** que aparezcan líneas `agente: registro …` al chatear.

## Cómo se vuelve atrás

- Rápido, sin tocar código: `PLUMA_FLUJO=nuevo` en Render.
- Al código exacto del 23/12: desplegar la rama `respaldo/produccion-enero-2026-12-23`, o revertir el merge del PR del agente en `produccion-enero`.

## Medición antes del cambio (guía de pruebas, 22 casos, modelo real)

| | Flujo nuevo | Flujo agente |
|---|---|---|
| Casos con fallas | 6 | 0–1 |
| Errores graves (enseña algo falso o da mal la solución) | 2 | 0 |
| Tiempo promedio por mensaje | 4,7 s | 6,7 s |
| Costo por mensaje | 0,0014 USD | 0,0026 USD |

Pendiente antes de activarlo: pruebas con alumnos reales en localhost (`scripts/agente-local.sh`).
