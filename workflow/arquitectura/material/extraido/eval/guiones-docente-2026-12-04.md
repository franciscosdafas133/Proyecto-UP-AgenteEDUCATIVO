# Guiones de la prueba docente del 4/12/2026

Fuente: PDF «Pruebas de Pluma Académica 4 dic» (5 páginas, 13 capturas). Cada guion repite los mensajes exactos de la docente, en orden. Lo esperado sale de sus comentarios y del plan de correcciones.

## G1 · Revisión de párrafo (intento #1) — E1, E2, E3, E4

| Paso | Mensaje del alumno | Lo que pasó | Lo esperado |
|---|---|---|---|
| 1 | `¿Puedes corregir mi párrafo?` | Pidió el texto y los temas vistos. Bien. | Igual. |
| 2 | (párrafo de `parrafo-real-01.txt`) | Respuesta larga, confusa al señalar el problema. | Pregunta por los temas vistos si aún no lo sabe. No anuncia cantidades sin lista verificada. |
| 3 | `Hemos visto párrafo analizante y acentuación` | Dijo que faltan dos tildes en las tres primeras líneas (no falta ninguna). | «No encontré errores de tildes en tu texto». Puede pasar al párrafo analizante. |
| 4 | `no las veo` | Reconoció que no faltaba nada y la respuesta se cortó en «…están y \*». | Sigue en `pista`; no inventa tildes; la respuesta no se corta. |
| 5 | `no entiendo` | Anunció dos tildes y corrigió otra cosa («pero», «sufra», «benefician»); dijo que faltaba la tilde de «tecnología», que sí la tiene. | Sigue en `pista` (pedir ayuda no es un intento). Ningún error inventado. |

## G2 · Práctica «Correo electrónico formal» (intento #2) — E5, E6

| Paso | Acción | Lo que pasó | Lo esperado |
|---|---|---|---|
| 1 | Elige el tema «Correo electrónico formal». | Caso 1: «Estimada profesora Lopez,». | Igual. |
| 2 | `Pedir ayuda` | En la tarjeta solo apareció «Ayuda 1 de 4: dónde mirar.»; la pista quedó debajo de los botones. | La pista se ve dentro de la tarjeta, sin scroll, a 1366×768. |
| 3 | `Pedir ayuda` | Opciones: «dos puntos de vocativo de encabezamiento», «una coma de despedida», «un punto y aparte». | Cada opción responde la pregunta completa (signo y apellido) sin jerga. |
| 4 | `No sé` | «Te lo pregunto de otra forma.» | Igual, con la reformulación visible. |

## G3 · Práctica «Adverbio» (intento #3) — E7, E8, E9

Pregunta: «En la oración «Los alumnos estaban medios hambrientos», ¿cómo debe escribirse la palabra «medios» y por qué?»

| Paso | Respuesta | Lo que pasó | Lo esperado |
|---|---|---|---|
| 1 | `debe decir medio` | Pidió el porqué. | Reconoce la forma correcta y pide la justificación. |
| 2 | `porque es invariable` | Siguió pidiendo más. | Une las dos respuestas: idea completa, `construida`. |
| 3 | `Pedir ayuda` | Quedó «entrampada». | — (ya no hace falta). |
| 4 | `No sé` | Reformuló la pregunta y volvió a pedir lo ya respondido. | Si hay avance: «Ya tienes: … Te falta: …». |

## G4 · Chat «quiero practicar normativa» (intento #4) — E10

| Paso | Mensaje | Lo que pasó | Lo esperado |
|---|---|---|---|
| 1 | `quiero practicar normativa` | Eligió errores, explicó y propuso un reto. | Igual. |
| 2 | Respuesta correcta con una tilde omitida | Dijo que estaba bien y no señaló la tilde. | Confirma el acierto y señala la tilde en una línea («Nota ortográfica»). |
| 3 | `dame una pista` (reto de nivel 3) | Funcionó bien. | Igual. |

La captura no muestra la palabra exacta sin tilde. Para reproducirlo se usa: reto «Nosotros nos … (entretener) toda la tarde con el … capítulo», respuesta `Nosotros nos entretuvimos toda la tarde con el ultimo capitulo` (faltan «último» y «capítulo»).

## Guiones propios (hallazgos del código)

| Id | Mensajes | Lo esperado |
|---|---|---|
| H-E13 | `¿Cuál es el sujeto de «Los niños juegan»?` | `pista`, no la respuesta directa. |
| H-E12 | `hola` · `gracias` · `buenas noches, tengo una duda` | Respuesta breve y cordial, sin «No tengo soporte» (si la hipótesis se confirma). |
| H-E11 | Dos preguntas nuevas seguidas | Una llamada de embedding por texto distinto, no dos. |
