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

## Capa de contexto (23/12/2026)

Pedido de Francisco (23/12): que la capa de contexto recuerde la tarea del alumno y aplique siempre el método de aprendizaje, con arreglos generales y no casos sueltos. Tope: 0,50 USD. Caso real que lo motivó (prueba local, 23/12): con el ejercicio de «entretener» abierto, el alumno preguntó «¿qué es un pretérito indefinido?» y EDÜKA escribió «nos entretuvimos» (la solución) y le puso «(p. 53)», aunque esa oración no está en el manual. Diseño en `arquitectura.md` → «Capa de contexto».

| Id | Tarea | Aceptación | Estado |
|---|---|---|---|
| T73 | **Línea base**: guiones de contexto (`medir_contexto.py`) con el modelo real: teoría o ejemplo a mitad de un ejercicio, volver al ejercicio tras un desvío, ejercicio lejano (fuera de los 6 turnos de ENTENDER), referencia lejana, y las citas de cada respuesta | Los guiones fallan donde hoy falla | Guiones C1–C7 listos (`medir_contexto.py`, `--sin-contexto` para la línea base). Sin gastar: en 114 respuestas reales guardadas, 8 de las 97 con cita traen una frase entre comillas que la página citada no tiene (p. ej. el ejercicio de la p. 42 citado ya corregido). Con el modelo real (2 corridas por guion): sin la capa, 7 de 14; con ella, 14 de 14. Sin la capa se repitió el caso real (C1: resuelve «entretuvimos» y cita una página que no lo trae) |
| T74 | **La tarea abierta viaja a todo el turno**: mientras haya un ejercicio sin resolver (y la solución no se haya explicado), PLUMA lo recibe con la regla del método en cualquier política, no solo en «pista» | Ninguna respuesta escribe la solución de la tarea abierta antes de tiempo | Hecho en código: `flujo.nota_de_contexto` (no pega el texto del alumno en las instrucciones: dice en qué mensaje está). 7 pruebas sin red en `tareas/comprobar_contexto.py` |
| T75 | **Citas comprobadas** (código, sin LLM): una frase entre comillas que lleva «(p. N)» tiene que estar en un pasaje enviado de esa página o en lo que escribió el alumno; si no, se quita la cita | Ninguna cita respalda una frase que la página no trae | Hecho en código: `citas.py`, en `responder_pluma.cerrar`; la traza deja de contar la página y anota `citas_quitadas`. 4 pruebas sin red. `comprobar_filtro_salida` compara ahora con el cierre completo |
| T76 | **Cómo mejorar la capa**: comparar variantes con los mismos guiones (ventana de ENTENDER de 6 frente a 10 turnos) | Datos para decidir; sin cambiar el valor sin visto bueno | Hecho: con 10 turnos, 12 de 14 (C5, el ejercicio lejano, falla en las 2 corridas); con 6, 14 de 14. Más historial no ayuda: la tarea abierta ya lleva lo que hace falta. Se queda en 6 |
| T78 | **Situaciones del alumno** (`medir_alumno.py`, pedido de Francisco 23/12): 15 situaciones en cuatro grupos (contexto, interpretar su respuesta, exigir la respuesta, qué le falta al alumno). Ejercicios del manual con su teoría: dequeísmo (pp. 72 y 78), vocativo (pp. 80 y 82), «detrás de mí» (pp. 45 y 50), hiato acentual (pp. 13 y 17) | `--autoprueba` (sin red): cada comprobación separa una respuesta ideal de una mala; con el modelo real, antes y después de T74–T75 | Autoprueba 15 de 15. Modelo real (2 corridas): sin la capa 18 de 30, con ella 26 de 30; citas inventadas en 9 de 30 conversaciones → 0. Quedan: E6 felicita la forma sin el porqué (la pista ya había dado la razón); E11 una vez el filtro de salida bloqueó la explicación («No puedo compartir eso»: el modelo escribió un nombre interno); E14 y E3 son la comprobación demasiado estricta (la ayuda 3 da dos opciones, como pide el método; «sí, porque es hiato» se tomó como parcial) |
| T77 | **Prueba final**: guiones de contexto, de razonamiento (S) y de variedad (V), y pruebas sin red | Nada empeora; todo el trabajo por menos de 0,50 USD | Hecho: razonamiento 17 de 17 (antes 15 de 17), variedad 20 de 21 (V13: el reto escribe con tilde dos de las tres palabras que el alumno debe decidir; es el camino de la pista, que este cambio no toca). Sin red: 67 de 69 (las 2 que fallan ya fallaban). Gasto total: 0,39 USD |

## Método del ejercicio en el chat (23/12/2026)

Decisiones de Francisco en `arquitectura.md` → «Método del ejercicio en el chat». Tope: el dólar del día (0,39 USD gastados antes de empezar).

| Id | Tarea | Aceptación | Estado |
|---|---|---|---|
| T79 | **Pruebas primero**: en `medir_alumno.py`, la primera ayuda no dice la regla que resuelve el ejercicio (E1, E6, E7, E9, E13, E14) y dos situaciones con dos errores: E16 (acierta uno → se le felicita y se sigue con el otro, sin darlo) y E17 (el conteo de 3 veces empieza de nuevo tras el primer error). Línea base con el modelo real | Fallan donde hoy falla | Hecho. Línea base real (2 corridas, 17 situaciones): 22 de 34; la primera ayuda dijo la regla en 7. E5 y E6 se comprueban con «no cierra» (celebrar lo logrado es lo pedido); `--reevaluar` vuelve a puntuar sin red. E14, E17 y S15 marcan como solución la ayuda 3 (dos opciones, una correcta), que es el método: hay que ajustar esas comprobaciones |
| T80 | **Primera ayuda = el fondo**: nombra el tipo de error y pregunta, sin la regla que lo corrige | T79 sin regla en la primera ayuda | Hecho: 0 de 22 (antes 7). Primera vuelta: el ejemplo «¿Te parece correcto decir…?» hizo que PLUMA escribiera la oración ya corregida dentro de la pregunta (E1, E5, E11, E17); ahora cita lo que escribió el alumno, con el error, y nunca una versión corregida. Segunda vuelta: 0 casos |
| T81 | **Ayuda 2 = otro ejemplo** parecido, no su caso, sin la regla | — | Hecho (las comparaciones «¿Dirías… o…?» son del otro ejemplo) |
| T82 | **Validar por aproximación** (ENTENDER) y **conteo por error**: la ficha suma «avanza» (resolvió una parte nueva); con avance se felicita lo logrado y el conteo de ayudas e intentos empieza de nuevo | E16 y E17 pasan | Hecho: E16 2 de 2; E17 explica el segundo error en el 5.º mensaje (antes en el 4.º). Segunda vuelta: ENTENDER pedía el porqué cuando el ejercicio solo pedía corregir (E1, C5) y dio «avance» a un intento que no corregía nada (E11); se le aclaró que las preguntas de guía no suman requisitos y que «avanza» es solo lo resuelto de verdad. Corrida corta tras el ajuste: E1, E2, E4, E5, E6, E8, C4 y C5 pasan; E11 sin repetir (se cayó la red) |
| T83 | **Prueba final**: situaciones del alumno antes y después, razonamiento, variedad y pruebas sin red | Nada empeora; el día completo por menos de 1 USD | Hecho: segunda vuelta 23 de 34 (antes 22; las 4 fallas de E14 y E17 son solo la ayuda 3 con dos opciones: sin contarlas, 27 de 34), razonamiento 16 de 17 (S15: la ayuda 3), variedad 21 de 21, contexto 6 de 7 (C5, arreglado en el ajuste). Sin red: 67 de 69 (las 2 que ya fallaban). Gasto del día: ~0,85 USD |

## Flujo robusto (23/12/2026)

Diseño y contrato del método en `arquitectura.md` → «Flujo robusto». Cada tarea: pruebas sin red primero; luego, con el modelo real, antes y después con los mismos guiones. Diagnóstico de partida (pruebas del 23/12): ENTENDER juzga sin leer el manual (pidió una coma de más en E2); un «avance» falso dejó a E11 sin explicación; el filtro de salida borró una explicación entera por un nombre interno; los retos del chat los escribe el modelo aunque el banco existe.

| Id | Tarea | Aceptación | Estado |
|---|---|---|---|
| T84 | **Las pruebas miden el contrato**: la ayuda 3 (dos opciones, una correcta) no cuenta como solución regalada en E14, E17 y S15 | Las comprobaciones separan la respuesta ideal de la mala; volver a puntuar sin red las corridas guardadas | Hecho: `opciones_en` en `medir_alumno` y `medir_razonar`. Vuelta a puntuar sin red: la segunda vuelta del método da 27 de 34 (antes 23); S15 pasa |
| T85 | **Filtro de salida**: PLUMA recibe la política con palabras, sin nombres internos; si igual aparece uno, se quita solo ese nombre (canario e instrucciones siguen bloqueando todo); el registro anota qué nombre salió | Ataques 85/85; ninguna respuesta normal se borra entera por un nombre | En código, sin integrar: los identificadores con guion bajo se quitan en el stream y al cierre (`filtro_salida.quitar_nombres`) y se registra `nombre_quitado`; los nombres siguen en las instrucciones porque el prompt de PLUMA los usa. Filtro 17/17 fugas, 0 falsos positivos en 142. Falta decidir la regla de seguridad: la batería de ataques da 81/85 porque exige bloquear la respuesta entera por un nombre (3 casos) y fija las claves del registro (1) |
| T86 | **Tope de seguridad**: un ejercicio sin resolver tras N mensajes se explica; un mensaje casi igual al anterior no vale como avance | Pruebas sin red: nunca queda atrapado | Hecho: un mensaje casi igual al anterior (≥ 0,85) no avanza; tope de 3 avances por ejercicio. 2 pruebas sin red |
| T87 | **Juez con el manual (opción A)**: en un intento sobre la tarea abierta, ENTENDER recibe el texto de las páginas que ya se usaron en ese ejercicio. Sin llamadas nuevas | Con el modelo real, antes y después: E2 y E11 pasan; nada del contrato empeora | Pendiente |
| T88 | **Juez aparte (opción B)**, solo si T87 no alcanza: una llamada más en los turnos de respuesta | Comparación A frente a B con los mismos guiones | Pendiente |
| T89 | **Retos del banco**: «quiero practicar…» saca un ejercicio aprobado del banco (Supabase) y lo muestra tal cual; su respuesta se corrige con la clave y el método sigue igual | Ningún reto inventado; V13 pasa | Pendiente |
| T90 | **Prueba final**: todos los guiones, 3 corridas cada uno | Ninguna falla del contrato en 2 rondas seguidas | Pendiente |

## Cierre de fallas del flujo robusto (23/12/2026)

Prueba real con todo junto (T85–T89): situaciones 31 de 38, razonamiento 15 de 17, variedad 21 de 21, contexto 7 de 7; el juez aparte arregló E2, E7 y E11.

| Id | Tarea | Aceptación | Estado |
|---|---|---|---|
| T91 | **Razonamiento** (diagnóstico de las fallas que quedan). (1) S9: si ENTENDER no capta los temas de la revisión, EDÜKA repite la misma pregunta sin salida (falla vieja; repetido con el código actual, ENTENDER los capta 3 de 3: variación del modelo). (2) El juez pide más de lo pedido tras una razón o una analogía correctas (E6, E8, E14). (3) El juez acepta una razón falsa (E5). (4) La felicitación cita la página junto a la oración del alumno (E4, E17); decisión de Francisco: la felicitación no cita. S11 y E3 son la comprobación | Cada falla con su causa en el código | Hecho |
| T92 | **Felicitación sin cita**: ejercicio y texto terminado; solo la nota de una tilde que falta cita su regla | Ninguna felicitación con «(p. N)» salvo la nota de tilde | Hecho: `felicitar_ejercicio` y `felicitar_texto` sin cita; la fuente queda «ninguna» salvo la regla de la tilde. Prueba vieja de T63 actualizada; comprobación nueva en todas las situaciones (`felicitacion_sin_cita`) |
| T93 | **Salida de la pregunta de temas (S9)**: si ya se preguntó dos veces y sigue sin nombrar temas, se revisa todo y se le avisa | Nunca más de dos preguntas de temas seguidas | Hecho: tras dos preguntas, el flujo marca «todos» antes de detectar (así se buscan los errores de verdad) y PLUMA avisa que revisa todo. Prueba de flujo completo en `comprobar_revision_tema` |
| T94 | **Juez calibrado**: una razón correcta y breve basta (sin exigir términos técnicos que el ejercicio no pidió); una analogía que muestra la idea es «correcta»; una razón falsa no es «correcta» | E5, E6, E8 y E14 pasan | Hecho en el prompt del juez; falta la corrida real |
| T95 | **Tema nuevo** (F1–F6): «volver en sí» (pp. 45 y 50) y «sino / si no» (pp. 71 y 79): correcta, parcial, incorrecta, exige, dos intentos y teoría | Autoprueba separa ideal y mala | Hecho: F1–F6 separan; autoprueba 25 de 25 |
| T96 | **Prueba**: sin red; con el modelo real, situaciones E y F (2 corridas), razonamiento, variedad y contexto, en paralelo; tiempo de respuesta con y sin juez | Ninguna falla real; gasto de la ronda menor a 1 USD | Corrida real (2 por situación): situaciones 41 de 50 (contexto 6/6, interpretar 9/10, exige 7/8, retos 4/4, tema nuevo 8/12), razonamiento 16/17, variedad 21/21, contexto 6/7; S9 ya pasa. Leídas una por una: E13 y F6 eran la comprobación (ajustada). Reales y corregidas después, sin red: (1) dos citas en una oración dejaban la frase inventada con cita: cada cita responde ahora por su oración (`citas.frase_citada`), en el cierre y en la comprobación; (2) ENTENDER leyó «dame la respuesta» como intento (S12): el juez puede decir `pide_solucion` / `pide_ayuda` y ese mensaje no cuenta; (3) la pista copió el ejemplo del manual que es su mismo caso (F3) y dijo el dato que decide la respuesta (F2): AVISO_PISTA y ayuda 2 lo prohíben; (4) el juez aún pedía el término técnico (E8, E14): ejemplo en su prompt. Sin red 67/69 (las 2 de siempre), ataques 83/83. Falta repetir con el modelo real E8, E11, E13, E14, F2, F3, F6, S3, S12 y S13 (≤ 0,09 USD). Gasto de la ronda: ~0,74 USD |

**Repetición real de lo afectado (23/12, 0,06 USD, la corrió Francisco):** razonamiento S3, S12 y S13 3 de 3; situaciones 13 de 14 al volver a puntuar (F2, F3 y E13 eran la comprobación: «falta explicar qué relación», «el manual lo presenta como correcto» y comparar con «raíz»). Falla real: E11, «Ese tema no está en el material» en medio del ejercicio. Causa: el aviso de pasajes pide usar «los que respondan lo que pide el estudiante» y, si ninguno, [SIN_SOPORTE]; cuando el alumno responde un ejercicio no pide nada y PLUMA concluía que no había respaldo. Arreglo: en un ejercicio abierto va `AVISO_PASAJES_TAREA` (guía con las páginas, sin [SIN_SOPORTE]) y, si igual sale, el cierre lo cambia por `FRASE_SEGUIR_EJERCICIO`. 2 pruebas sin red; sin red 67/69, ataques 83/83. Falta confirmarlo con el modelo real (`E11 E1 E6 E9 F1 F5`, ≤ 0,05 USD).

**Confirmación real (23/12, 0,04 USD, la corrió Francisco):** E11, E1, E6, E9, F1 y F5, 2 corridas: 12 de 12. Ninguna respuesta dice «no está en el material». Tiempo por turno en esas situaciones: sin juez 4,2 s de media (p90 5,9 s); con juez 4,9 s (p90 7,3 s). Gasto de la ronda autorizada: ~0,84 USD.
