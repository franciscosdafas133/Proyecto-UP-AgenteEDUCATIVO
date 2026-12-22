# TASK-64 — Revisión de párrafos: decidir con la docente (pendiente)

**Depende de:** TASK-59 (el paso 1 ya reconoce el pedido de revisión y los textos cortos)  
**Entrada:** `../revision.py`, `../revision_manual.py`, prompt en `../responder_pluma.py` (sección 4), documento «AGENTE IA TUTOR»  
**Salida:** decisiones anotadas aquí y cambios acotados en esos archivos

## Objetivo

La docente espera que EDÜKA marque los errores de normativa y explique cómo corregirlos. Hoy hay cuatro decisiones que lo impiden; son de enseñanza, no fallas del código.

## Preguntas para la docente

1. Hoy se ve un error a la vez y el alumno debe encontrarlo. ¿Mostrar todos juntos o seguir uno a uno?
2. Hoy puntuación y concordancia solo se marcan si el alumno dijo que vio esos temas; si no, solo tildes. ¿Marcarlos siempre?
3. Hoy se dice la regla pero no la forma corregida. ¿Dar la forma corregida?
4. Hoy solo se buscan tildes, puntuación y concordancia. ¿Agregar otros errores (b/v, mayúsculas, queísmo…)?

## Decisiones (22/12/2026, Francisco)

- Cuando el alumno manda un texto, EDÜKA primero le pregunta qué errores quiere que busque, referidos a un tema del manual.
- Temas posibles: cualquier tema del manual.
- Primero el modelo detecta todos los errores del texto con lo que ya sabe y los agrupa por tema. Solo guía en el tema que el alumno pidió.
- Después busca en el manual la regla de cada error. Se queda solo con los errores que cumplen ambas cosas (el modelo lo ve y el manual lo respalda) y explica con lo que dice el manual.
- EDÜKA conoce todos los errores de ese tema en el texto, pero no da la solución: guía al alumno a encontrarlos con el método socrático ya definido (preguntas 1 y 3).
- Pendiente de la docente: confirmar estas decisiones.

## Flujo acordado (22/12/2026, Francisco)

1. El alumno manda su texto o su duda.
2. El modelo identifica los errores del texto y pregunta de qué tema quiere que los revise.
3. Con los dos datos (los errores y el tema elegido) arma una sola búsqueda: el tema más el caso que ya conoce (ej.: «tildes: tilde en hiato»). Una búsqueda, no dos, para no gastar tokens.
4. Explica cada error con la regla recuperada, guiando al alumno con el método socrático.

Lo clave es que la recuperación sea buena. Se mide con párrafos de errores conocidos (`medir_revision.py`, `extraido/eval/revision-casos.json`).

## Implementado (22/12/2026, sin commit)

- `revision.py` (por tema), `entender.py` (`revisar_temas`, `revisar_dice`), `flujo.py` (`revisar_por_tema`), `temas_manual.py`, `esquemas.py`.
- El tema vale solo si el alumno lo nombró: sus palabras tienen que estar tal cual en el mensaje.
- Y (modelo y manual): el error queda si la búsqueda del tema trae su teoría y si PLUMA encuentra la regla en esas páginas; si no, no se marca.
- Rapidez (decidido por Francisco): primero se pregunta el tema y luego se buscan solo los errores de ese tema. Medido: la detección de todo el párrafo de la docente tardaba 15-18 s (3 de cada 4 tokens eran razonamiento); ahora la pregunta sale en ~2 s y elegir el tema tarda 7-14 s.
- Tildes: el código le pasa a PLUMA el dato exacto de la palabra (aguda, termina en «s»), sin nombrarla.
- Pruebas sin red: `tareas/comprobar_revision_tema.py` (16). Prueba real: 4 conversaciones, 0,014 USD.

## Termina cuando

Cada pregunta tiene respuesta de la docente y la revisión de un párrafo de prueba con la cuenta demo sigue esas respuestas.

## Prohibido

Decidir estas preguntas sin la docente.
