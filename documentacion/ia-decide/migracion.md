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

- **Producción pasa al flujo agente desde el código:** el `Dockerfile` fija `PLUMA_FLUJO=agente` en la imagen (23/12/2026). No hace falta tocar el panel de Render.
- Fuera de la imagen (pruebas, `npm run dev` sin la variable) el valor por defecto de `config.py` sigue siendo `nuevo`. El flujo anterior queda entero en el código.
- Cambios que sí afectan al flujo nuevo:
  - `revision._es_texto`: si se pidió revisar y el mensaje es solo el texto (sin «corrige…» delante), un texto de 40 caracteres o más ya cuenta como texto. Antes hacían falta 200.
  - `proveedor_openai`: ahora entiende los resultados de herramientas. Solo se usa cuando hay herramientas.
- El resto solo corre con `PLUMA_FLUJO=agente`: `agente.py` y la clave `agente_revisar` en `flujo.fluir`.

## Cómo se activa

Al hacer merge del PR #79 en `produccion-enero`, Render despliega solo (auto-deploy) y la imagen nueva ya trae `PLUMA_FLUJO=agente`. Para comprobarlo, en Render → **Logs** tienen que aparecer líneas `agente: registro …` al chatear.

Si el panel de Render tiene una variable `PLUMA_FLUJO` propia, esa manda sobre la imagen: hay que borrarla o ponerla en `agente`.

## Cómo se vuelve atrás

- Rápido, sin tocar código: `PLUMA_FLUJO=nuevo` en Render → **Environment**. Render reinicia y vuelve el flujo anterior.
- Desde el código: cambiar `PLUMA_FLUJO=agente` por `PLUMA_FLUJO=nuevo` en el `Dockerfile` y hacer merge en `produccion-enero`.
- Al código exacto del 23/12: revertir el merge del PR #79 en `produccion-enero` (el estado anterior está en `respaldo/produccion-enero-2026-12-23`).

## Medición antes del cambio (guía de pruebas, 22 casos, modelo real)

| | Flujo nuevo | Flujo agente |
|---|---|---|
| Casos con fallas | 6 | 0–1 |
| Errores graves (enseña algo falso o da mal la solución) | 2 | 0 |
| Tiempo promedio por mensaje | 4,7 s | 6,7 s |
| Costo por mensaje | 0,0014 USD | 0,0026 USD |

Pendiente antes de activarlo: pruebas con alumnos reales en localhost (`scripts/agente-local.sh`).
