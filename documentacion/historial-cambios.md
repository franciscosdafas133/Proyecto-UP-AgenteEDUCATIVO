# Historial de cambios en producción

Base de conocimiento de lo que entró a producción, en orden, con dónde mirar y cómo revertirlo. Render despliega `produccion-enero` (servicio `pluma-academica`, auto-deploy). Cada cambio nuevo agrega una fila arriba.

Reglas del registro:
- Una fila por cada merge a `produccion-enero`, con el commit del merge (el que se revierte) y el documento que explica el cambio.
- Si un cambio necesita algo fuera de git (variable de Render, secreto, migración), va en la columna «Fuera de git».
- Antes de un cambio de arquitectura se deja una rama `respaldo/…` con el estado anterior.

## Estado actual

| Qué | Valor |
|---|---|
| Rama desplegada | `produccion-enero` |
| Flujo del tutor | `agente` (lo fija el `Dockerfile`; una variable `PLUMA_FLUJO` en Render manda sobre él) |
| Proveedor e índice | OpenAI (`PLUMA_PROVEEDOR=openai`), índice `2026-12-18-openai` (`text-embedding-3-large`) |
| Último respaldo | `respaldo/produccion-enero-2026-12-26` → `41d7688` (flujo agente, antes de T9-T12) |

## Cambios en `produccion-enero`

| Fecha | PR | Merge | Qué cambió | Dónde está explicado | Fuera de git |
|---|---|---|---|---|---|
| 26/12/2026 | (este PR) | (este PR) | **Revisión de párrafos (T9-T12):** solo se explica un error si el manual trae su regla (cita textual comprobada por el código; sin cita no se marca), también en los casos de un ejercicio; cada error con su tema verdadero y sin tope de temas; la guardia revisa la pista de un texto; lo pedido que no es tema del manual se le dice al alumno; las pp. 127-130 (letras) pasan a ejercicio en el índice; el respaldo va en paralelo (turno de pista 15-18 s en vez de 21-31 s). | `documentacion/ia-decide/tareas.md` (T9-T12) | Ninguno. `PLUMA_GUARDIA_REVISION=0` en Render apaga la guardia de la pista |
| 23/12/2026 | — | (este PR) | Este historial de cambios y la decisión DEC-26 en `workflow/ejecucion/decisiones.md`. | `documentacion/historial-cambios.md` | — |
| 23/12/2026 | #79 | `0b9f7de` | **Flujo agente (DEC-26):** una IA lee la conversación y decide; el código cuenta intentos y ayudas, comprueba los errores del caso con el manual, frena la solución anticipada y los errores inventados, y comprueba aguda/llana/esdrújula. Pasa a ser el flujo de producción. | `documentacion/ia-decide/` (`decision.md`, `tareas.md`, `migracion.md`) | Ninguno. Para volver: `PLUMA_FLUJO=nuevo` en Render |
| 23/12/2026 | — | `3902c7b` | Commit vacío para probar el auto-deploy de Render. | — | Render conectado a GitHub (app de Render instalada) |
| 23/12/2026 | #78 | `b0a4f29` | Capa de contexto, juez aparte y método del ejercicio (T73–T96). | `documentacion/arquitectura-nueva/arquitectura.md`, `tareas.md` | — |
| 22/12/2026 | #76 | `9edfb63` | El tutor razona antes de responder; revisión de textos por tema (TASK-64, T66–T72). | `documentacion/arquitectura-nueva/` | — |
| 21/12/2026 | #73 (con #74 y #75) | `a80c1e8` | Seguridad del tutor, la web y la CI (T00–T37); integridad académica (T50–T58); respuestas correctas y fuentes (T59–T65). | PR #73, `documentacion/arquitectura-nueva/tareas.md` | — |
| 20/12/2026 | #72 | `d0875d9` | El flujo nuevo vuelve a enseñar como el de `main`. | `documentacion/arquitectura-nueva/` | — |
| 19/12/2026 | #71 | `8a25553` | Ingreso con Google para cuentas de la UP. | PR #71 | Ver PR #71 |
| 18/12/2026 | — | `3084b2d` | Tutor con OpenAI: entender, buscar y decidir en un flujo general (base de `produccion-enero`). | `documentacion/intencion-tutor-openai.md`, `documentacion/arquitectura-nueva/` | `OPENAI_API_KEY` y Secret File `pluma_indice_url` en Render |

Antes de `produccion-enero` (hasta el 14/12/2026) los cambios entraban a `main`: PR #45 a #69. Se listan con `git log --merges --oneline main`.

## Cómo revertir un cambio

```bash
git switch produccion-enero && git pull
git revert -m 1 <merge>      # el commit de la columna «Merge»
git push                     # Render despliega solo
```

Para el flujo del tutor no hace falta revertir: `PLUMA_FLUJO=nuevo` en Render vuelve al flujo anterior en el acto. Detalle en `documentacion/ia-decide/migracion.md` y, para fases y tags, en `workflow/ejecucion/como-revertir.md`.
