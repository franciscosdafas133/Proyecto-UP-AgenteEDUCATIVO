# Flujo de EDÜKA con OpenAI (versión para producción)

Estado: medido el 18/12/2026 contra Gemini, con el mismo banco y el mismo juez. Rama local `arquitectura-nueva`.

## Reglas básicas

1. Entender bien lo que pide el alumno.
2. Darle lo mejor del manual.
3. Si no está en el manual, decirlo. No inventar.
4. Gastar poco: como máximo 2 llamadas al LLM por mensaje (3 si revisa un texto, como hoy).

## Modelos en producción

| Uso | Modelo |
|---|---|
| Entender (ficha) y responder (PLUMA) | `gpt-5.6-luna`. PLUMA con razonamiento «low» |
| Búsqueda | `text-embedding-3-large`, 3072 dimensiones, 194 pasajes |

El juez (`gpt-5.5`) solo se usa para medir; el tutor no lo llama.

## Flujo

```
Mensaje del alumno
│
├─ ¿Adjunto o quiz en curso? ──► camino de siempre (responder_pluma._fluir), con el mismo enchufe
├─ ¿Pide práctica? (la app) ──► ruta de práctica, como hoy
│
▼
1. ENTENDER · llamada 1 (entender.py). Esquema JSON fijo. Ve el mensaje, 4 turnos y el índice del manual.
   quiere      explicar | ejercicio | pista | solucion | intento | revisar | objeta | rae | quiz |
               social | aclarar | volcado | otro
   sigue_tema · tema · seccion (código del índice o null) · consultas (1–2, con palabras del manual)
   palabra (RAE)
   Si falla o tarda > 4 s: ficha mínima (busca con el mensaje tal cual; PLUMA lee y entiende).
│
├─ social o aclarar ──► PLUMA sin buscar, como en main (2 llamadas)
├─ volcado ──► rechazo fijo. FIN · 1 llamada
│
▼
2. BUSCAR · embeddings (flujo.buscar_ancho)
   · Puntúa 40 páginas por consulta y se queda con 8.
   · CADA EJERCICIO VA CON SU TEORÍA: si la primera página es un ejercicio, la teoría de su tema entra 2.ª
     (la de la sección que eligió la ficha, si es del mismo tema). En práctica, la teoría trae su ejercicio.
   · En un seguimiento, entran primero las páginas del tema abierto (guardadas en la sesión).
│
├─ mejor parecido < piso (0,402, calibrado y guardado con el índice) ──► frase fija. FIN · 1 llamada
│
▼
3. DECIDIR · una sola tabla (flujo.decidir): intención + soporte + intentos → política
   ejercicio, pista, intento, solucion, quiz (reto) → pista · 2.º intento → explicar_solucion · rae → citar_rae · …
   Como en main: pedir la solución no salta la pista antes del 2.º intento.
│
▼
4. INSUMOS · RAE (API, sin LLM) si quiere = rae · revisión en todos los turnos, como en main (texto a corregir
   o tildes de una respuesta corta); lee la ficha traducida a las intenciones de main (flujo.A_MAIN)
│
▼
5. PLUMA · llamada 2, streaming. Prompt de sistema y notas por turno IGUALES a main, más solo esto:
   · Recibe cada página con su etiqueta: «Teoría · …», «Ejercicio · …».
   · Usa solo las que responden y las marca [P#]; si ninguna responde, [SIN_SOPORTE] → frase fija.
   · Lo que atribuya al manual debe estar en una página enviada.
   · En una pista: no escribe la palabra u oración corregida; guía con una pregunta.
│
▼
6. CIERRE · «Fuente: …» con las páginas marcadas (responder_pluma.responder_turno, sin cambios)
```

## Resultado contra Gemini (main)

| | Gemini (main) | Este flujo |
|---|---|---|
| Juez: aciertos (16 casos, sin RAE) | 14 | **15** |
| Juez: nota media | 1,91 | **1,92** |
| Pone la página de la fuente | 5 de 8 | **7 de 8** |
| Conducta correcta (17) | — | 17 |
| Búsqueda: le llega la página correcta (25 comunes) | 25 | 24 |
| Búsqueda: le llega la teoría del tema (25 comunes) | 25 | 25 |
| Preguntas del curso rechazadas por error (210 variantes) | — | 0 |
| Preguntas de fuera rechazadas | — | 16 de 17 (la otra la lee PLUMA) |
| Llamadas al LLM por mensaje | 2 | 1,6 |
| Costo por 1000 mensajes | — | ~0,66 $ |

## Tarea abierta y respuesta del alumno (plan del 21/12/2026)

**Problema** (prueba de la profesora, repetida con OpenAI el 21/12): el tutor no reconoce cuando el alumno responde bien. Sigue preguntando, «da vueltas», insiste con un error ya corregido, pierde el párrafo y regala la solución de un error que el alumno no intentó.

**Causa.** No es una capa rota; falta la tarea:
- **ENTENDER** sabe *qué hace* el alumno («intento»), pero no *sobre qué*. Ve 4 turnos cortados a 600 letras: un párrafo se le pierde a las 2 vueltas.
- **DECIDIR** es una tabla fija: «intento → pista». No existe «respondió bien».
- **La revisión de párrafos** guarda los errores con su corrección, pero solo mira el error que toca, y exige la corrección exacta.
- **Los intentos** se cuentan por ejercicio, no por error.
- **Se busca en el manual** aunque el alumno solo esté respondiendo.

**Diseño** (sin llamadas nuevas al LLM):

```
1. TAREA ABIERTA (código, sin LLM). Se arma con lo que ya guarda la sesión, sin copiar texto del alumno:
   · Párrafo: la lista de errores verificados (fragmento → corrección, pendiente o resuelto).
   · Ejercicio: el mensaje que lo abrió (se ubica por su huella en el historial) y la última pregunta de EDÜKA.
2. ENTENDER (llamada 1) recibe la tarea, y la ficha suma:
   · respuesta: correcta | parcial | incorrecta | null (solo si quiere = intento)
   · motivo: una frase. Si es correcta, por qué; si es parcial, qué falta.
   · corrige: los números de los errores del párrafo que el alumno corrigió en este mensaje.
   Una razón breve cuenta («gerundio de posterioridad», «está usado como adjetivo»).
3. DECIDIR
   · correcta, sin errores pendientes → FELICITAR: «¡Correcto! + motivo + ¿seguimos con el tema o
     prefieres otra cosa?». Sin búsqueda y sin PLUMA: 1 llamada.
   · correcta o corrige, con errores pendientes → PLUMA confirma lo logrado y guía el error siguiente.
   · parcial → PLUMA reconoce lo logrado y pregunta solo por lo que falta.
   · incorrecta → pista. La solución sale tras 2 intentos sobre ESE error (REQ-12).
   · intento, parcial o incorrecta en un tema abierto → reusa las páginas guardadas, sin búsqueda nueva.
4. REVISIÓN: un error se marca resuelto si ENTENDER lo pone en «corrige» y el código confirma que el
   mensaje trae las palabras de la corrección. Vale para cualquier error pendiente, no solo el actual.
```

**Práctica socrática** (`socratico.py`, otro motor): ya suma las partes entre mensajes y validó el cofre. Falla en «gerundio de posterioridad», porque el juez no acepta el nombre del error como justificación. Se agrega esa regla a `SISTEMA_CLASIFICAR`: misma llamada, mismo costo.

**Fuera de este plan** (observaciones de la profesora para después): marcar con checks y rojo en el quiz; quitar sintaxis del simulacro del parcial; análisis sintáctico por grupos de palabras; aviso de que hay más información abajo en la pantalla.

**Prueba:** los casos de la profesora (párrafo, Unamuno y cofre) con el modelo real, turno por turno, por menos de 0,50 USD. También las pruebas sin red: respuesta correcta, parcial, incorrecta, corrige un error que no era el actual y respuestas basura.

**Resultado (21/12/2026, modelo real, 0,08 USD en total con las pruebas previas):**

| Caso | Antes | Ahora |
|---|---|---|
| Párrafo: «son grandes» | Lo ignoraba y regalaba la tilde | «¡Bien!…» y sigue con la tilde, sin regalarla |
| Párrafo: «¿hay algo más?» | Volvía a preguntar por la concordancia ya corregida | Sigue con lo pendiente |
| Párrafo: último error corregido | — | «¡Muy bien! Ya no quedan errores…», sin búsqueda ni PLUMA |
| Unamuno (chat): «y murió» | Otra pista | «¡Correcto!» + razón + «¿quieres otro ejercicio?» |
| Cofre (chat) | «Exacto, ¿y…?» (daba vueltas) | «¡Correcto!» al primer intento |
| Práctica: «gerundio de posterioridad» | No contaba como porqué | Cuenta (2 de 2 corridas) |
| Práctica: «y murió» solo | Variaba entre corridas | Cuenta como corrección (2 de 2) |

Pruebas sin red: `comprobar_flujo_nuevo.py` (8 nuevas), batería de ataques 85/85. ENTENDER tarda de 1,2 a 2 s con la tarea (límite: 4 s).

**Recuperación de un texto a revisar (T60).** Al revisar «tecnología», PLUMA explicó una regla de agudas. Causa: se buscaba con el párrafo tal cual (y, si ENTENDER fallaba, con todo el texto), y los embeddings traían páginas que «se parecen» al tema del texto (correo formal, sintaxis), no a sus errores. Además, la regla de cada tilde la escribía el modelo que detecta los errores.
- Primero se lista lo que está mal (la revisión) y se leen las páginas de esas reglas, ubicadas por la frase que las define (hiato acentual, reglas generales, tilde diacrítica, coma, concordancia), no por número de página. La del error actual va primero.
- La regla de una tilde la pone el código según la clase verificada (`revision.REGLA_TILDE`).
- Resultado con el modelo real: cita p. 13 (hiatos) y p. 12, explica «hiato» para «tecnología» y «aguda» para «así».

**Pendiente:** el cierre dice «Fuente: ninguna» en algunos turnos aunque cite páginas.

## Capa de razonamiento (propuesta del 22/12/2026, por aprobar)

Pedido de Francisco: un flujo robusto que responda bien a cualquier respuesta o falla del alumno, sin atajos. Hoy el código decide en muchos lugares por separado y algunos terminan el turno antes de tiempo. Ningún paso ve todo junto.

**Cómo responde hoy a las respuestas y fallas** (guiones de la docente, 22/12, modelo real):

| Situación del alumno | Hoy | Lo esperado |
|---|---|---|
| Acierta todo | Frase fija de felicitación, sin revisar su respuesta | Felicita, dice por qué y ofrece seguir |
| Acierta, pero le falta una tilde (E10) | Felicita y no dice nada de la tilde | Felicita y señala la tilde con su regla, sin dar la grafía corregida |
| Pide resolver un caso dado («¿cómo debe corregirse…?») | A veces lo resuelve entero en el primer turno | Lo guía (es «hacer», no «saber») |
| Pregunta el porqué de algo ya escrito bien («¿por qué lleva tilde «árbol»?») | Lo explica | Igual: explica conectando la idea con la regla (decisión de Francisco, 22/12). Solo se guía cuando pide la respuesta directa sin esforzarse |
| Pista sobre una palabra sin tilde («arbol») | Una vez la escribió corregida («Árbol») | El código la deja como la escribió el alumno, en el stream y al cierre (`revision.tapar_tildes`); no toca diacríticas ni otras palabras |
| Acierta una parte | Reconoce lo logrado y pide lo que falta | Igual |
| Se equivoca | Pista | Igual |
| Pide ayuda varias veces («no capto», «sigo sin verlo», «ni idea») | La misma pregunta tres veces | Cada ayuda, más concreta que la anterior y sin repetirse |
| Pide la solución antes de 2 intentos | Pista | Igual (REQ-12) |
| Escribe basura | No cuenta como intento | Igual |
| Texto: error que el código no comprueba («mas difícil») | El código lo cambia por un caso general y PLUMA adivina mal la función | Se conserva lo que dijo el revisor («adverbio de cantidad»), marcado como no comprobado |
| Texto: un tema sin errores | Lo repite en cada turno | Lo dice una vez |

**Diseño (decidido por Francisco el 22/12: el razonamiento va dentro de ENTENDER; flujo simple y pocas llamadas):**

```
1. SEÑALES (código, sin LLM): la tarea abierta, cuántos intentos y ayudas lleva el alumno en ella,
   las preguntas que EDÜKA ya hizo y los avisos ya dados (memoria de la sesión).
2. ENTENDER + RAZONAR (llamada 1, la de siempre). Con el mensaje y esas señales devuelve la ficha
   de hoy y además el plan:
     logrado · falta · tildes de su respuesta (palabra → corregida) · acción (felicitar, guiar,
     explicar la solución, pedir el tema, aclarar) · nivel de ayuda (1 pregunta orientadora,
     2 la idea con otro ejemplo, 3 dos opciones o completar la frase) · idea de la siguiente pregunta.
3. COMPROBAR (código). Las tildes pasan por la regla (acentuacion.py); las que no se comprueban no
   se señalan. La solución solo tras 2 intentos; el nivel no salta escalones; la siguiente pregunta no
   repite una anterior. Si la llamada falla o tarda, decide la tabla de hoy.
4. BUSCAR (embeddings), como hoy, si hace falta material.
5. RESPONDER. PLUMA (llamada 2) escribe desde el plan. Si el plan es felicitar y no falta nada, el
   código arma la felicitación con el plan, sin PLUMA.
```

**Llamadas:** 2 por mensaje (1 si solo felicita). La revisión de tildes de una respuesta corta deja de ser una llamada aparte: la hace ENTENDER y la comprueba el código. La revisión de un texto (por tema) sigue siendo su propia llamada.

**Regla del código:** el código reemplaza solo lo que puede comprobar (la clase de una tilde, los intentos, las páginas). Lo que no puede comprobar queda como lo dijo el modelo, marcado.

**Costo:** ENTENDER escribe un poco más (el plan): uno o dos segundos más. Se mide en T71.

## Capa de contexto (propuesta del 23/12/2026)

**Problema** (prueba local, 23/12): con un ejercicio abierto, el alumno preguntó teoría y EDÜKA resolvió el ejercicio y citó una página que no trae lo citado.

**Causa.** El contexto no se pierde: ENTENDER ve la tarea abierta y PLUMA ve los últimos 16 mensajes. Falla lo que se hace con él:
- La tarea abierta solo la recibe ENTENDER. A PLUMA solo le llega «no des la respuesta» en una pista; al explicar teoría no sabe que hay un ejercicio que proteger.
- El código convierte [P#] en «(p. N)» sin mirar si lo citado está en esa página.

**Diseño** (sin llamadas nuevas):
```
1. CONTEXTO (código). La tarea abierta (ejercicio sin resolver o texto con errores pendientes) viaja a PLUMA
   en cualquier política, con la regla del método: responde lo que pide, sin escribir la solución de su tarea,
   y si le sirve para la tarea, lo devuelve a intentarla. Deja de aplicar cuando la tarea se cierra o cuando
   EDÜKA ya explicó la solución (3.ª vez o 2 intentos).
2. TRAZABILIDAD (código). Antes de mostrar, cada frase entre comillas con «(p. N)» se busca en los pasajes
   enviados de esa página y en los mensajes del alumno. Si no está, se quita la cita: el manual no la respalda.
```

## Método del ejercicio en el chat (decidido por Francisco, 23/12/2026)

1. **Teoría:** no hay acierto ni error; se explica con el manual.
2. **Ejercicio:** no se resuelve. La primera ayuda nombra el fondo del problema (qué tipo de error es) sin decir la regla que lo corrige ni cómo queda; puede preguntar «¿te parece correcto decir…?».
3. **Si se traba:** no se regala la pista; se da otro ejemplo parecido (no su caso) para que vea el patrón y vuelva a su caso.
4. **Validar:** con el contexto (a qué ejercicio responde). Si se acerca bastante, es correcta aunque no sea exacta; si no tanto, se le explica lo que falta; si está lejos, no.
5. **Varios errores:** cada error resuelto se felicita («¡Correcto el primero!») y se sigue preguntando por el siguiente. Hasta 3 veces por error antes de explicarlo; el conteo empieza de nuevo con cada error resuelto. Se felicita siempre lo logrado: evita la frustración.
6. **Retos y quiz:** salen del banco de Supabase, no se inventan (pendiente).

## Flujo robusto: la IA piensa, el manual manda, el código vigila (aprobado por Francisco, 23/12/2026)

La recuperación se queda como está (búsqueda ancha, 8 pasajes): es robusta. Cambia quién decide cada cosa.

```
1. ENTENDER (IA)    qué quiere y a qué tarea responde
2. BUSCAR (código)  páginas del manual (como hoy) + clave del banco si la tarea es del banco
3. JUZGAR           solo si respondió una tarea: con clave, el código; sin clave, la IA leyendo la página
4. DECIDIR (código) el método (contrato de abajo), conteo por error y tope para que nunca quede atrapado
5. EXPLICAR (IA)    PLUMA escribe desde esa decisión, solo con las páginas enviadas
6. REVISAR (código) citas reales, sin solución regalada, sin nombres internos
7. TRAZA (código)   páginas usadas, veredicto y su página, clave usada, citas quitadas → sala docente
```

**Contrato del método** (todas las tareas se aceptan contra esto; las pruebas lo comprueban):
1. Teoría: se explica con el manual y cita la página real.
2. Ejercicio: no se resuelve. Ayuda 1: el fondo del problema, sin la regla, con una pregunta sobre lo que escribió (con su error). Ayuda 2: otro ejemplo, no su caso. Ayuda 3: dos opciones. A la 3.ª vez, o con 2 intentos fallidos (REQ-12), explica la solución y le pide explicarla con sus palabras; su explicación se juzga.
3. Pedir la solución no cuenta como intento.
4. Se valida por aproximación. Lo logrado se celebra y se sigue con lo que falta; con varios errores, hasta 3 veces por error.
5. La felicitación dice por qué y ofrece otro ejercicio, uno más difícil u otro tema. **No cita página** (decisión de Francisco, 23/12): el alumno ya respondió; solo se cita cuando se da información del manual (por ejemplo, la regla de una tilde que le falta).
6. La tarea abierta se protege en cualquier pregunta: nadie la resuelve por él.
7. Ninguna cita sin respaldo; ninguna solución en una pista; las tildes del alumno no se corrigen en una pista.
8. Los retos y el quiz salen del banco, no se inventan.

## Decisiones tomadas con datos

| Decisión | Por qué |
|---|---|
| La ficha no veta temas «fuera del curso» | Con veto rechazaba 13 de 210 preguntas del curso (lecturas: Hubble, Aristóteles). Sin veto, 0 |
| Cada ejercicio con su teoría, en vez de forzar la sección primero | Forzar la sección arreglaba unas preguntas y rompía otras; el par asegura las dos piezas |
| Intención «ejercicio» → pista | Sin ella, «¿cuál es el sujeto de…?» se respondía entero (C15) |
| Aviso de pista y de fidelidad en PLUMA, siempre | Antes dependían de listas de palabras. Corrigió C02; C10 sigue fallando (agrega una regla que no estaba en las páginas enviadas) |
| Sin el envoltorio Instruct/Query | Es de HippoRAG para su modelo; con OpenAI empeora (35 frente a 33 de 42) |

## Lo que cambia para el alumno respecto de main

Verificado contra `main`:

- Sin cambios: el prompt de sistema de PLUMA, `pedagogia.py`, `revision.py`, `quiz.py`, `trazabilidad.py`, `socratico.py`, `quiz_practico.py` y `foto.py`.
- Sin cambios: las notas por turno de main (reto con ejemplo del banco, texto argumentativo, «eso», «punto final», RAE y revisión).
- Saludos y aclaraciones los sigue respondiendo PLUMA.
- Lo único nuevo en la nota de cada turno:
  - las páginas son candidatas, traen su etiqueta teoría o ejercicio, y se usan solo las que responden;
  - nada se atribuye al manual si no está en una página enviada;
  - en una pista no se escribe la palabra u oración ya corregida.

La medición del 18/12 (15 de 16, nota 1,92) se hizo antes de devolver los saludos a PLUMA y las notas de main. Por eso las llamadas por mensaje suben de 1,6 a cerca de 1,7.
