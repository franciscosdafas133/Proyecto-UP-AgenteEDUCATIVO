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
| Proveedor e índice | OpenAI (`PLUMA_PROVEEDOR=openai`), índice `2027-0-openai` (`text-embedding-3-large`) |
| Último respaldo | `respaldo/produccion-enero-2026-12-28-fase2` → `e8ca3b6` (antes de la fase 3: la IA piensa con el método, T22-T31) |

## Cambios en `produccion-enero`

| Fecha | PR | Merge | Qué cambió | Dónde está explicado | Fuera de git |
|---|---|---|---|---|---|
| 29/12/2026 | #111 | `6ca01d7` | **Quiz, simulacros, página impresa y repaso.** El quiz vuelve a la misma pregunta al recargar; los simulacros de la Práctica 3 y el final traen análisis sintáctico; se muestra la página impresa del manual; Mi repaso cuenta los quizzes. Para volver atrás, revertir el merge. | PR #111 | — |
| 29/12/2026 | #110 | `1fe0062` | **Revisión de párrafos: seguir el hilo sin regalar respuestas.** La corrección cuenta solo si está en el lugar del error; al corregir una coma no se exige otra tilde pendiente; el mismo error no se anota dos veces; cada error lleva su propio conteo de ayudas (la regla de otra forma, dos opciones y, a la tercera, la respuesta explicada). El código frena la pista que trae escrita la corrección. Una versión nueva del párrafo se revisa entera antes de cerrar. El mensaje de respaldo ya no dice que no hay errores si queda alguno. Buscar un tema sin página de teoría ya no corta la respuesta. | `workflow/arquitectura/material/tareas/comprobar_parrafos_union.py` | No. Se revierte con `git revert -m 1 1fe0062` |
| 28/12/2026 | (este PR) | — | **Fase 3, arreglos de la prueba en vivo.** El detector hace dos pasadas sobre un texto y las une (`PLUMA_DETECCIONES_TEXTO`, 2): una sola no veía a veces «aun» o «exámenes». Una duda sobre una palabra de su propio texto que no es un error («¿ti lleva tilde?», «¿rio?», «¿aún?») la decide una revisión que razona con su oración: si está bien, se responde directo; si no, se guía. La revisión de teoría deja aplicar las reglas del manual (había vuelto cauta la respuesta de «guion»). El revisor del método frena presentar dos errores a la vez en un texto. Si corrige bien con una razón falsa, la felicitación corrige la razón con el dato del sistema. | `documentacion/ia-decide/tareas.md` (Fase 3) | Ninguno. `PLUMA_DETECCIONES_TEXTO=1` vuelve a una pasada. Para volver atrás: revertir el merge (respaldo `respaldo/produccion-enero-2026-12-28-fase2`, o revertir solo este merge) |
| 28/12/2026 | #108 | `48110b4` | **Fase 3: la IA piensa con el método (T22-T31).** Razonamiento del agente «medium» (mismo modelo). Si el alumno escribe la corrección de un error de su texto, cuenta como corrección (no como ejercicio nuevo). Lo que no está en la lista de errores no se declara correcto. «¿Está bien / lleva tilde?» sobre algo bien escrito se responde directo solo si el revisor y la IA coinciden; un análisis siempre se guía. Lo que el manual no explica (b/v, h, verbos irregulares) se marca solo si una segunda revisión lo confirma. «La concordancia» = sujeto, verbo y adjetivo. El revisor también revisa el método (reconocer lo logrado, no repetir la pista, responder lo preguntado, página de la regla) con una sola reescritura y sin caer en la pista fija; la teoría se compara con las páginas leídas. Sale de la ronda 2 del banco (15 de 55). | `documentacion/ia-decide/tareas.md` (Fase 3, T22-T32) | Ninguno. `PLUMA_PENSAMIENTO_AGENTE=low` vuelve al razonamiento anterior; `PLUMA_SIN_REGLA=ocultar`, a no marcar lo que el manual no explica. Para volver atrás: revertir el merge (respaldo `respaldo/produccion-enero-2026-12-28-fase2`) |
| 28/12/2026 | #107 | `e8ca3b6` | **Fase 2: la IA lee al alumno en todo (T13-T20).** Con un párrafo en revisión, la IA ve los errores comprobados y dice qué hizo el alumno con cada uno (lo corrigió, lo encontró, lo intentó mal); el código solo confirma que la corrección esté escrita. La IA separa el saludo y el pedido del texto; sin tema nombrado se revisa lo visto en clase (sin menú); objetar en un ejercicio es un intento fallido (no da la solución en el acto); el caso lo copia la IA; no redacta la tarea del alumno; el rechazo del solucionario lo escribe la IA; un intento de cambiar las reglas va omitido y el ejercicio sigue; el filtro de salida no frena el método ni el contenido del curso. Sale de la prueba de 55 conversaciones del 28/12 (5 aprobadas). | `documentacion/ia-decide/decision.md` (Fase 2) y `tareas.md` (T13-T21) | Ninguno. Para volver atrás: revertir el merge (respaldo `respaldo/produccion-enero-2026-12-28`) |
| 28/12/2026 | #106 | `8d54547` | **Con un texto en revisión, la IA del agente lee primero cada mensaje (R1).** Antes todo mensaje iba directo a la revisión de párrafos y «quiero tocar temas ahora de verbo» seguía con las tildes. Ahora la IA decide: sigue con el texto (`seguir_revision`), cambia de temas (`revisar_texto` con los temas) o atiende otra cosa; en ese caso la revisión se conserva y una guardia frena la corrección de los errores pendientes. | `documentacion/entrega/tareas.md` (parte 6, local) | Ninguno |
| 28/12/2026 | #105 | `853bf28` | **Revisión de párrafos: encontrar el error no es corregirlo.** Si el alumno responde bien la pregunta (encuentra el error) pero no lo corrige, EDÜKA se lo reconoce y le pide escribirlo corregido; si lo corrige, lo felicita y sigue. La guardia de la pista deja confirmar lo que el alumno ya nombró. Caso real del 28/12 («¿qué palabra debería llevar tilde?» → «mama»). | `documentacion/entrega/tareas.md` (parte 6, local) | Ninguno |
| 28/12/2026 | #104 | `981df3a` | **Agente más robusto (A1-A6):** aviso si OpenAI corta la respuesta; plazo del turno (`PLUMA_PLAZO_TURNO`, 60 s): vencido, responde el código y no un error; si el revisor de la solución no da veredicto, sale la pista de respaldo (también en la guardia de párrafos); el ejercicio guarda su enunciado (el reto o el caso del alumno ya anonimizado, hasta 2000 caracteres; decisión de Francisco) para conversaciones largas; vencido el plazo, la memoria del ejercicio vuelve a la de antes del mensaje; `revisar_texto` lleva los temas pedidos y la revisión no vuelve a llamar al modelo para entenderlos. | `documentacion/entrega/tareas.md` (parte 5, local) | Ninguno. `PLUMA_PLAZO_TURNO` ya existía |
| 28/12/2026 | #103 | `17158c7` | **Revisión de párrafos: no poder buscar no es «el manual no lo trae».** Si la búsqueda de la regla o la llamada a OpenAI fallan (corte de red, respuesta ilegible), se intenta una vez más; si vuelve a fallar, el error queda «sin comprobar»: no se muestra, el alumno lee «No pude revisar ahora…» y se vuelve a mirar en su mensaje siguiente. Antes quedaba para siempre como «el manual no lo explica». El límite por minuto y la sobrecarga no se repiten aquí: ya los repite el proveedor (PR #93). | `respaldo.py` (docstring, punto 4) | Ninguno |
| 26/12/2026 | #101 | (este PR) | **Revisión de párrafos (T9-T12):** solo se explica un error si el manual trae su regla (cita textual comprobada por el código; sin cita no se marca), también en los casos de un ejercicio; cada error con su tema verdadero y sin tope de temas; la guardia revisa la pista de un texto; lo pedido que no es tema del manual se le dice al alumno; las pp. 127-130 (letras) pasan a ejercicio en el índice; el respaldo va en paralelo (turno de pista 15-18 s en vez de 21-31 s). | `documentacion/ia-decide/tareas.md` (T9-T12) | Ninguno. `PLUMA_GUARDIA_REVISION=0` en Render apaga la guardia de la pista |
| 26/12/2026 | #93 | `ee35ea0` | Práctica corregida y que no regala la respuesta, temas por lo visto en clase, mensajes del chat, reintento ante límites de OpenAI, reenviar confirmación, y acceso solo para inscritos (apagado). | PR #93, `workflow/borrar-datos.md` | Migraciones `20261226210000_borrar_datos.sql` y `20261227110000_solo_inscritos.sql` en Supabase |
| 26/12/2026 | #92 | `083bfdc` | Redacciones del quiz: criterios propios de cada ejercicio y solo lo visto en clase. | PR #92 | — |
| 26/12/2026 | #91 | `6afd184` | Inicio: avance del ciclo. | PR #91 | — |
| 26/12/2026 | #90 | `60b2825` | Sintaxis: nota más justa por función. | PR #90 | — |
| 26/12/2026 | #89 | `7f82694` | Botón de sugerencias en chat, quiz y práctica. | PR #89 | Migración de sugerencias en Supabase |
| 26/12/2026 | #88 | `77df3ad` | El tutor usa el manual 2027-0. | PR #88 | Secret File `pluma_indice_url` en Render y secreto `PLUMA_INDICE_URL` en GitHub |
| 26/12/2026 | #87 | `a986dc8` | Chat: menos esperas a la base antes de responder. | PR #87 | — |
| 25/12/2026 | #86 | `45080eb` | Quiz: guardado más rápido y redacciones corregidas en paralelo. | PR #86 | — |
| 25/12/2026 | #85 | `74a8762` | Corrección de párrafos: solo lo visto en clase según el calendario, menos avisos falsos y más errores encontrados. | `workflow/fichas/2026-12-24-parrafos.md` | — |
| 24/12/2026 | #84 | `bd92b30` | Tanda D (cierre del PR 2): vista del desarrollador, nombres en la sala docente, centro de control, diagnóstico y modo de pruebas. | PR #84 (`integracion/tanda-d`) | — |
| 24/12/2026 | #83 | `a4fa5d4` | Tanda C: práctica socrática, simulacros, inicio en celular y archivos del índice del manual 2027-0. | PR #83, `workflow/formato-indice.md` | — |
| 24/12/2026 | #82 | `e3e623d` | Tanda B: prueba de entrada y encuesta de hábitos. | PR #82 | Migración `20261224100000_prueba_entrada.sql` en Supabase |
| 24/12/2026 | #81 | `43aacb1` | Tanda A: calendario del curso, cupos de concurrencia, corrector del quiz e ingreso con términos. | PR #81, `workflow/privacidad.md` | Variables opcionales de cupo (`chat-ia/.env.example`) |
| 23/12/2026 | #80 | `41d7688` | Este historial de cambios y la decisión DEC-26 en `workflow/ejecucion/decisiones.md`. | `documentacion/historial-cambios.md` | — |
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
