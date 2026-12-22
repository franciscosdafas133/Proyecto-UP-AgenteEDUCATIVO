# Tareas (propuesta)

Cada tarea termina cuando Francisco aprueba su resultado. Ninguna gasta API sin avisar antes el monto. Presupuesto de prueba: 3 $.

Rama local `arquitectura-nueva`, desde `main`, sin commit ni push.

| Id | Tarea | Estado | Costo |
|---|---|---|---|
| T1 | **Índice de temas del manual**: `temas_manual.py` → `extraido/temas-manual.json`. Sale del CONTENIDO del manual (pág. 3) y de los subtítulos de cada tema | Hecho | 0 $ |
| T2 | **Banco de pruebas**: `medir_flujo.py`, con 42 preguntas del curso, sus variantes (sin tildes, tipeo, saludo, coloquial), 20 de fuera, 33 casos de ficha, 17 conversaciones y el juez. Tiene freno de gasto (`--max`) | Búsqueda medida (abajo); ficha, conversaciones y juez sin correr | 0,06 $ gastados |
| T3 | **Ficha nueva** (llamada 1): `entender.py`, con esquema fijo, índice de temas, respuesta corta en saludos y aclaraciones, y ficha mínima si falla | Hecho y probado sin red | 0 $ |
| T4 | **Búsqueda ancha** (8 páginas, hasta 2 consultas, páginas del tema abierto) y **pisos** guardados con el índice (`calibrar_piso.py`) | Hecho: piso 0,402 con text-embedding-3-large | < 0,001 $ |
| T5 | **Ramas del flujo** (`flujo.py`), en una sola tabla de decisión: `decidir()` | Hecho: 23 pruebas sin red (`tareas/comprobar_flujo_nuevo.py`) | 0 $ |
| T6 | **Enchufe de proveedor**: `proveedor_openai.py` y el cambio en `responder_pluma.py` (`pedir`, `pedir_flujo`, `embeber`). PLUMA con razonamiento low y streaming | Hecho. Pasan las mismas 47 pruebas que en `main`, más la nueva | 0 $ |
| T7 | **Prueba final contra Gemini** | Por correr | ~1,00 $ |

## Pasos que quedan, en orden, con su costo

1. `python3 calibrar_piso.py`: reescribe la ficha del índice large y calibra los pisos (< 0,001 $).
2. `python3 medir_flujo.py ficha --max 0.05`.
3. `python3 medir_flujo.py busqueda --max 0.15`.
4. `python3 medir_flujo.py conversaciones --max 0.10`.
5. `python3 medir_flujo.py juez --max 0.60`.

Total estimado: unos 0,85 $. Los pasos 4 y 5 se repiten una vez para confirmar.

## Resultado de la recuperación (18/12/2026)

42 preguntas del curso con su página correcta, cada una en 5 formas: original, sin tildes, con tipeo, con saludo y coloquial (210 en total). Además, 17 preguntas de fuera del curso.

| | Búsqueda sola (como main) | Flujo nuevo (ficha + búsqueda) |
|---|---|---|
| Página correcta entre las 5 primeras | 42 de 42 en cada forma | 41 de 42 en cada forma (E21) |
| Página correcta en 1.er lugar | 35–36 de 42 | 34–36 de 42 |
| Tema correcto en 1.er lugar | 38 de 42 | 38 de 42 |
| Preguntas del curso rechazadas por error | 1 de 210 (un tipeo) | 0 de 210 |
| Preguntas de fuera rechazadas | 16 de 17 | 16 de 17 (la otra pasa a PLUMA, que lee las páginas) |

Cambio decidido con estos datos: la ficha ya no veta temas «fuera del curso». Con veto rechazaba 13 de 210 preguntas del curso: las lecturas del manual (Hubble, Aristóteles) no aparecen en el índice de temas. Sin veto, 0 de 210.

Los «no primera» que quedan caen casi todos en una página que también responde. «Oración simple» la definen la pág. 5 y la pág. 90. E21 (revisar tildes) trae las reglas de acentuación (págs. 12–14) y no la 18.

## Producción (18/12/2026)

| Id | Tarea | Estado |
|---|---|---|
| P1 | **Flujo**: `arquitectura.md` con el diseño final y el resultado contra Gemini | Hecho |
| P2 | **Programación para producción**: manifiesto del índice large (`manifiesto-indice.json`, versión `2026-12-18-openai`), `render.yaml` (`OPENAI_API_KEY`, `PLUMA_PROVEEDOR=openai`), `chat-ia/.env.example`, URL de OpenAI configurable (`PLUMA_OPENAI_URL`) | Hecho |
| P3 | **Prueba sin gastar**: `tareas/comprobar_produccion.py` levanta un OpenAI falso en la máquina y corre los procesos de Render: `responder_pluma.py` por stdin y `servidor_pluma.py` (`/health`, `/v1/flujo` con streaming, `/v1/responder`). Suite completa: 49 de 59; las 10 que fallan ya fallaban en `main` | Hecho, 0 $ |

### Pasos que hace Francisco para subir a producción

1. **Cambiar la clave de OpenAI.** La actual se pegó en el chat. Crear una nueva y fijar un tope de gasto en OpenAI (Settings → Limits).
2. **Subir el índice.** Subir `workflow/arquitectura/material/extraido/embeddings.json` (12 MB, el large) al bucket del índice, en `indice/2026-12-18-openai/embeddings.json`. Luego crear la URL firmada de esa carpeta y ponerla en el Secret File `pluma_indice_url` de Render. El build la verifica con el manifiesto (SHA-256 y tamaño).
3. **Render.** Agregar `OPENAI_API_KEY` en el panel. `PLUMA_PROVEEDOR=openai` ya viene en `render.yaml`.
4. **Git.** Hacer commit en la rama `arquitectura-nueva` con los archivos nuevos y llevarla a `main`. Render despliega `main`.
   - Archivos nuevos: `entender.py`, `flujo.py`, `proveedor_openai.py`, `temas_manual.py`, `extraido/temas-manual.json`, `calibrar_piso.py`, `medir_flujo.py`, `comparar_busqueda.py`, `tareas/comprobar_flujo_nuevo.py`, `tareas/comprobar_produccion.py`.
   - Archivos modificados: `config.py`, `responder_pluma.py`, `extraido/embeddings-meta.json`, `extraido/manifiesto-indice.json`, seis pruebas fijadas al camino de main, `render.yaml`, `Dockerfile` (solo un comentario) y `chat-ia/.env.example`.
5. **Volver atrás sin tocar código:** `PLUMA_PROVEEDOR=gemini` y `PLUMA_FLUJO=main` en Render, con el índice de Gemini en el Secret File.

## Respuesta del alumno y fuentes (21/12/2026)

Diseño y resultados en `arquitectura.md` → «Tarea abierta y respuesta del alumno».

| Id | Tarea | Estado |
|---|---|---|
| T59 | **Tarea abierta**: ENTENDER ve la tarea y juzga el intento. Lo correcto se felicita sin búsqueda ni PLUMA; los errores del texto corregidos se resuelven aunque no sean el actual; los intentos se cuentan desde el último logro | Hecho (765d132) |
| T60 | **Páginas de los errores**: un texto a revisar lee las páginas de las reglas de sus errores, no las que se parecen al texto. La regla de cada tilde la pone el código | Hecho (ba1c4e7) |
| T61 | **Siempre la fuente**: «Fuente:» lista también las páginas que PLUMA cita como «(p. N)», si están entre las enviadas; la pista recortada conserva su fuente; la felicitación cita la página de la regla (texto) o la del tema abierto (ejercicio). Una página citada que no se envió no entra en la fuente | Hecho |
| T62 | **Prueba general con el modelo real** (0,02 USD): chat (conceptos, dudas, ejercicio correcto, parcial, mal dos veces, pide la solución, cambia de tema y vuelve, fuera del curso, saludo, reto), práctica socrática (de una, en partes, mal y luego bien, con ayudas) y quiz (armar y corregir). Arreglado: la felicitación citaba la página del último tema conversado (ahora, la de la sección del intento); las pistas sin cita nombran la teoría enviada; «¡Correcto! Es correcto» repetido | Hecho |

Hallazgos de T62 que no son del código o quedan pendientes:
- «¿Cuándo lleva tilde "solo"?» → «no está en el material». Es correcto: la p. 14 solo trae «Solo yo lo sé» como ejemplo de «sé».
- RAE: no se pudo probar en local (falta `RAE_API_KEY`; en Render está configurada).
- Simulacro del parcial: sigue sacando «Análisis de sujeto y predicado», «Proposiciones» y «Conjunciones» (`temarios_quiz.json`). Hace falta el cronograma de la profesora para saber qué temas entran.

## Felicitación y fuentes con criterio pedagógico (21/12/2026)

Idea: la profesora pidió validar de inmediato y que el alumno no se frustre. El manual es su referencia (las páginas pueden cambiar entre versiones). Cada respuesta tiene que reforzar lo aprendido, mostrar dónde repasar y ofrecer el siguiente paso.

| Id | Tarea | Aceptación | Estado |
|---|---|---|---|
| T63 | **Implementación**: (1) La felicitación nombra lo que hizo bien y por qué, reconoce el esfuerzo si necesitó intentos, indica la página para repasar y ofrece tres caminos: otro ejercicio del tema, uno más difícil u otro tema. La apertura varía: «¡Correcto!», «¡Muy bien!», «¡Exacto!». (2) En un texto corregido nombra las reglas trabajadas, sus páginas y ofrece practicar esas reglas. (3) La pista termina orientando al manual («Puedes apoyarte en la teoría de la p. N») cuando no cita página; a PLUMA se le pide citarla con [P#] | Sin «correcto» repetido; ninguna felicitación ni pista sin página si hubo material; la página es la de la sección o de la regla, nunca la de otro tema | Hecho |
| T64 | **Revisión**: pruebas sin red de cada caso (con intentos y sin ellos, texto, pista sin cita, sin página conocida), la batería de ataques y una prueba real corta (menos de 0,01 USD) para ver las pistas | Todo pasa; las pistas reales citan página | Hecho: 53 pruebas del chat, 85/85 ataques; con el modelo real (0,005 USD) las pistas terminan «Puedes repasar la regla en el manual (p. N)» y las felicitaciones varían y citan la página |
| T65 | **Citar como antes**: sin frases «está en la p. N» ni «Puedes repasar…». La página va entre paréntesis al final de la frase que la usa, más la línea «Fuente:». Vale para felicitaciones, pistas y textos | Hecho |

## Capa de razonamiento (22/12/2026, propuesta)

Diseño y tabla de situaciones en `arquitectura.md` → «Capa de razonamiento». Decidido por Francisco (22/12): el razonamiento va dentro de ENTENDER; flujo simple y pocas llamadas (2 por mensaje).

| Id | Tarea | Aceptación | Estado |
|---|---|---|---|
| T66 | **Casos de prueba**: cada fila de la tabla de situaciones como guion (sin red y con el modelo real), con lo esperado | Los guiones fallan hoy donde la tabla dice que falla | Hecho: `medir_razonar.py` (S1–S9, comprobación automática, `--reevaluar` sin red). Línea base 5 de 9 (0,02 USD): fallan S2 (tildes al acertar), S3 (resuelve el ejercicio en el primer turno), S5 (las ayudas no suben de nivel) y S9 (repite el aviso). S8 pasó esta vez y falló el 22/12 en `probar_miss`: inestable |
| T67 | **Señales**: los intentos, las ayudas, las preguntas ya hechas y los avisos dados se guardan en la sesión y llegan a ENTENDER | Cada turno tiene todas las señales antes de decidir, sin llamadas nuevas | Hecho: `flujo.pasos_en_tarea`, `preguntas_previas`; avisos dados en la revisión (`avisados`) |
| T68 | **ENTENDER razona**: la ficha suma el plan con esquema fijo (logrado, falta, tildes de su respuesta, acción, nivel, siguiente) | El plan es correcto en los guiones de T66; la llamada aparte de tildes de la respuesta desaparece | Hecho: `entender.py` suma `analisis` (va primero), `falta` y `tildes`; la llamada aparte de tildes de la respuesta corta ya no corre en el flujo nuevo. Plazo de la ficha 4 → 8 s (con 4 s caía la ficha mínima en S3 y S8) |
| T69 | **COMPROBAR**: las reglas del código sobre el plan (tildes por regla, REQ-12, escalones, sin repetir) y la vuelta a la tabla de hoy si ENTENDER falla | Ningún plan rompe REQ-12, ni da la corrección en una pista, ni cita una página no enviada | Hecho: tildes por `revision.tildes_de_respuesta` (regla); la diacrítica conserva la función del revisor; REQ-12 sin cambios |
| T70 | **RESPONDER desde el plan** y quitar las salidas tempranas que pierden información | Ninguna respuesta se salta la revisión de lo que escribió el alumno | Hecho: felicitación con las tildes comprobadas (sin la grafía corregida), nota de lo que falta, escalera de ayudas (`flujo.AYUDA`) |
| T71 | **Prueba final**: los guiones de T66 y todos los de la docente con el modelo real | Toda la tabla da lo esperado; menos de 0,10 USD | Hecho: `medir_razonar.py` 9 de 9 (antes 5 de 9); sin red 17 de 17 (8 nuevas en `tareas/comprobar_razonar.py`). Gasto de T66–T71: ~0,10 USD. Falta repetir los guiones de la docente (`probar_miss`) con presupuesto aparte. Método del chat (Francisco, 22/12, como TASK-67): guía la 1.ª y 2.ª vez; a la 3.ª (o con 2 intentos) explica la solución y pide explicarla con sus palabras o una analogía; su explicación se juzga (entendió → felicita, se acerca → valida y suma un detalle, no → otra vez sin repetir la solución). Pedir la solución no cuenta como vez (T50). Estrés: 17 guiones, 17 de 17 (0,058 USD); a mano: en S16 una pista escribió «Árbol» con tilde antes de explicar → arreglado: en una pista el código no deja escribir con tilde la palabra que el alumno escribió sin ella (`revision.tapar_tildes`, en el stream y al cierre); con el modelo real S2, S8, S16 y S17 pasan (0,010 USD) |
