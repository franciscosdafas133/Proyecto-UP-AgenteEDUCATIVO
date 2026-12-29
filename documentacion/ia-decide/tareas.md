# Tareas: la IA decide, el código vigila

Diseño en `decision.md`. Rama `experimento/ia-decide`. No se toca `produccion-enero` ni Render.

Regla de todas las tareas: el método de enseñanza no cambia. Cambia quién entiende la conversación: deja de hacerlo un menú de etiquetas y pasa a hacerlo la IA.

| Id | Tarea | Qué queda listo |
|---|---|---|
| T1 | **Interruptor.** `PLUMA_FLUJO=agente` manda el chat al flujo nuevo (`agente.py`). Adjuntos, fotos y quiz siguen por el camino actual. Con `nuevo` todo queda igual. | El flujo actual sigue intacto y el nuevo se prende con una variable. |
| T2 | **Instrucción de EDÜKA.** Una sola instrucción con quién es, cómo enseña (el método acordado, completo), cómo leer al alumno (apuro, frustración, insistencia, charla) y que todo sale del manual con su página. Se arma con las partes del prompt actual de PLUMA; no se inventan reglas nuevas. | La IA sabe qué hacer sin etiquetas. |
| T3 | **Herramientas.** `buscar_manual(consulta)` (usa la búsqueda actual: `buscar_ancho` + `emparejar`, con el piso), `pedir_reto(tema)` (saca el reto del banco aprobado) y `consultar_rae(palabra)`. La IA decide cuándo usarlas; puede buscar más de una vez. | La IA busca lo que necesita, no lo que adivinó una etiqueta. |
| T4 | **Estado del ejercicio en el código.** El código guarda el ejercicio abierto, su clave o su página, los intentos y las ayudas ya dadas (se reusan `tarea_abierta`, `clave_del_reto` y el juez). Al final de cada turno la IA anota con `registrar_turno` qué pasó (intento correcto, parcial o incorrecto; ayuda; teoría; charla). El código cuenta y, en el turno siguiente, le dice en qué ayuda va y si ya toca explicar la solución. | Los intentos se cuentan en el código, no a ojo. |
| T5 | **Guardia antes de enviar.** Si hay un ejercicio abierto y todavía no toca la solución, el juez revisa la respuesta antes de que salga. Si la trae, se rehace una vez con el aviso; si vuelve a traerla, sale una pista fija. Solo en esos turnos se espera la respuesta completa antes de mostrarla; los demás van en streaming. | No se filtra la solución antes de tiempo. |
| T6 | **Cierre igual que hoy.** «Fuente:» con las páginas enviadas y citadas, filtro de salida (`filtro_salida.py`) y frase fija si no hay material. Sin cambios. | Citas y seguridad como en producción. |
| T7 | **Localhost.** La misma app (`chat-ia`, `npm run dev`) con el proceso Python en `PLUMA_FLUJO=agente`. Un comando para levantar todo. | Se prueba con la interfaz de siempre en la máquina. |
| T8 | **Pruebas.** Los 22 casos de la guía con `nuevo` y con `agente`, y una segunda tanda con los mismos casos escritos de otras formas (cortado, jerga, inglés, «sí», charla) más los mensajes reales de las probadoras. Tabla: aciertos, reglas rotas, tiempo y costo por turno. | Se sabe si el flujo nuevo gana. |

Orden: T1 → T2 → T3 → T4 → T5 → T6 → T7, y T8 al final. Después de T7 se puede probar a mano en localhost mientras corre T8.

## Estado (23/12/2026)

- T1–T7 hechos. Código en `workflow/arquitectura/material/agente.py`; pruebas sin red en `tareas/comprobar_agente.py` (15, pasan). Localhost: `scripts/agente-local.sh` (puerto 3001).
- Caso A2 con el modelo real: recuerda el ejercicio, responde «¿ti lleva tilde?» e «y fe?» como dudas sin contarlas como intento, no pide aclaración dos veces y la guardia rehízo dos respuestas que daban la solución.
- Pendiente: el juez (el mismo de producción) marcó «parcial» la respuesta correcta del A2 y el tutor siguió pidiendo una tilde que no hacía falta.
- Guía completa (22 casos) con el modelo real, después de los arreglos: pasan 18. Con observaciones: A2 (la guardia volvió evasiva la respuesta a «¿ti lleva tilde?»), B2 (la pista trajo una página que no es la del tema), E3 (el banco no devolvió retos de gerundio y el tutor improvisó una pregunta), F3 (ante la objeción guía en vez de explicar la regla; choca con el método, contradicción 6 del informe).
- Arreglos generales tras la guía: qué es preguntar y qué es trabarse; el caso entre comillas sin ejercicio abierto es un ejercicio (con red de seguridad en el código); el juez «no es un intento» no cuenta; no felicitar un error; buscar antes de explicar; no responder lo ajeno al curso; la revisión de un texto pasa al flujo nuevo y se queda allí mientras espera el tema (`revision._es_texto` acepta un texto corto si se pidió revisarlo).
- Errores del caso (D3): el flujo nuevo tampoco tenía cómo impedir que el tutor señalara un error que el caso no tiene (el «lo que ve el modelo, respaldado por el manual» de TASK-64 solo corría sobre textos del alumno). El agente lo aplica al caso de un ejercicio: herramienta `comprobar_caso` (dos detecciones en paralelo + `revision.verificar` + respaldo del tema + página de la regla de T60); si la IA abre un ejercicio sin pedirlo, el código lo pide igual. La lista va a la IA, al juez y a la guardia, que además frena errores, temas o cantidades fuera de la lista. «Ninguno comprobado» no se presenta como «está bien» (el detector a veces no ve un error).
- Objeción (F3, REQ-15): acción `objeta` → `revisar_material`; no cuenta como intento, se explica la regla con su página y queda como explicado.
- Si la IA no logra una pista sin la solución tras dos intentos, sale una pista con el tema y la página de los errores comprobados.
- Guía completa tras estos cambios: D3 sin errores inventados en 3 de 3 corridas; F3 explica la regla en 3 de 3; 0,18 USD por guía; 7,5 s de promedio por turno.
- Fuera del agente por ahora: la nota de tildes de una respuesta corta (T68/T69) y los niveles de los retos (el banco no tiene niveles).

Pendiente: el modelo que razona y su esfuerzo (tiempo y costo por turno). Se mide en T8.

## T9 · Guardia en la revisión de un texto del alumno (26/12/2026)

**Problema.** La guardia de T5 solo corre con un ejercicio abierto. El párrafo del alumno lo revisa el flujo nuevo
(`flujo.revisar_por_tema`), donde lo único que frena inventos es una frase de la instrucción de PLUMA
(`responder_pluma.py`, «no anuncies cantidades ni errores que no estén ahí»). Prueba real del 26/12 (P1, tildes):
la lista comprobada estaba bien (3 de 3, ningún error inventado) y aun así la pista dijo «en esa oración hay dos
palabras» cuando había una.

**Código revisado.**

| Parte | Qué hace hoy | Cambio |
|---|---|---|
| `flujo.revisar_por_tema` | Guía el error actual con PLUMA por streaming. | En los turnos de pista con un error abierto, pide la guardia. |
| `responder_pluma.responder_turno` | Streaming con el filtro de salida. | Si el turno pide guardia: espera la respuesta completa, la revisa y la rehace (2 veces como máximo). Si sigue mal, sale la pista de respaldo. Los demás turnos no cambian. |
| `agente.revela_solucion`, `texto_de_errores`, `pista_de_respaldo` | La guardia de T5 y su lista comprobada. | Se reusan tal cual. La nota para rehacer pasa a una función (`nota_rehacer`) que usan los dos. |
| `config.py` | — | `PLUMA_GUARDIA_REVISION` (1 por defecto; 0 la apaga sin tocar código). |

**Qué recibe la guardia.** El texto del alumno, los errores pendientes de los temas elegidos con su corrección (son
todos) y el último mensaje del alumno. Frena la solución antes de tiempo y los errores, temas o cantidades que no
estén en la lista.

**Fuera de esta tarea.** La página que respalda un error se elige por tema y no por error (en P5 el gerundio quedó con
la p. 51, de verbos impersonales).

**Termina cuando.** Pruebas sin red de la guardia pasan y las 4 conversaciones de la prueba de párrafos siguen
encontrando los errores sin inventar.

**Resultado (26/12/2026).** Sin red: `comprobar_revision_tema.py` 39 y `comprobar_agente.py` 22, pasan. Modelo real,
4 conversaciones (P1 y P5, con tema y sin tema): errores encontrados 18 de 18, igual que antes; la pista de P1 ya no
dice «dos palabras»; la guardia rehízo 2 pistas que daban demasiado; 1 a 4 s más en esos turnos; 0,0165 USD (antes
0,0146). Visto en la prueba, fuera de esta tarea: con tema elegido, el modelo mete en ese tema errores de otros
(«recivir» quedó como «verbo», «valorados» como «sustantivo»), y por eso el respaldo trae la página del tema elegido.

## T10 · Cada error con su tema verdadero (26/12/2026)

**Problema.** Con un tema elegido, el esquema de la detección (`esquemas.detectar_tema`) solo deja poner los temas
elegidos. El modelo ve bien el error, pero si es de otro tema lo etiqueta a la fuerza con uno de los elegidos. Prueba
del 26/12 (el alumno pidió verbos, pronombres y sustantivo en P5): «recivir» → verbo, «practicas» → sustantivo,
«valorados» → sustantivo. El tutor guía un error que no es del tema pedido y lo respalda con la página equivocada
(p. 51). El código ya corregía esto solo para las tildes (`revision.verificar`: una tilde es siempre de Acentuación).

**Código revisado.**

| Parte | Qué hace hoy | Cambio |
|---|---|---|
| `revision.sistema_por_tema` | Pide errores solo de los temas elegidos y que cada uno vaya en uno de ellos. | Busca solo en los temas elegidos, pero cada error lleva su tema verdadero de la lista completa del manual. No se le pide buscar los otros temas. |
| `revision.detectar` | El esquema solo admite los temas elegidos. | El esquema admite todos los temas con errores de fragmento. |
| `revision.verificar` | Deja fuera los errores de temas no elegidos. | Sin cambio: con la etiqueta verdadera, ese filtro deja fuera lo que no es del tema pedido. |

**Termina cuando.** Pruebas sin red pasan y, con el modelo real, ningún error aprobado queda en un tema que no es el
suyo, sin perder los errores del tema pedido.

**Resultado (26/12/2026).** Sin red: `comprobar_revision_tema.py` 43 y `comprobar_agente.py` 22, pasan. Modelo real,
4 conversaciones (P4 pronombres, P5 gramática, P5 verbos, P6 verbos): 0 errores en un tema equivocado (antes, 3 de 4
en P5 gramática); los errores de los temas registrados, 4 de 4; 0,0146 USD. El modelo igual lista los errores de
otros temas, cada uno con su tema verdadero, y el código los deja fuera.

**Visto en la prueba, sin cambiar.** El alumno nombró seis temas («verbos, pronombres, concordancia, preposiciones,
artículos y adverbios») y quedaron tres: la ficha guarda como máximo 3 (`esquemas.ficha`, `maxItems: 3`, y
`entender.py`, `[:3]`). Antes de T10 los errores de los temas perdidos entraban mal etiquetados y eso lo tapaba.
Además «concordancia» no es un tema del manual y «verbos» no incluye «verboides».

**Decisiones de Francisco (26/12/2026).**
- Sin tope de temas: la ficha guarda todos los que nombra el alumno (hecho; `esquemas.ficha` y `entender.validar`).
- Lo que el tutor explica tiene que estar en el manual, sí o sí. La concordancia no tiene capítulo ni regla en el
  manual (solo una nota al pie en la p. 25, un caso de pronombres en la p. 45, un ejercicio en la p. 124 y una
  lectura en la p. 155): no se explica como tema.
- «Verbos» y «verboides» son temas distintos y no se mezclan (ya funciona así).

## T11 · Se explica solo lo que el manual dice (26/12/2026)

**Regla (Francisco).** El tutor puede encontrar errores, pero solo explica uno si el manual trae su regla. Lo mismo con
los temas: si el alumno pide algo que no es un tema del manual, no se cambia por otro.

**Problema.** (1) El respaldo es por tema: si la búsqueda trae teoría del tema, todos sus errores quedan respaldados,
aunque la página no diga la regla de cada uno (P6: la concordancia se explicó con la p. 51). (2) La regla que recibe
PLUMA es la frase que escribió el detector, no el texto del manual. (3) La nota de PLUMA traía de ejemplo «En esa
oración hay dos palabras para revisar» y PLUMA lo copiaba aunque hubiera una. (4) La pregunta del tema ofrece
«concordancia», que no es un tema del manual, y un tema que no es del manual se cambiaba por el más parecido.

**Lo que se vio en el manual.** La regla de un error puede estar en otro capítulo (la concordancia de sujeto y verbo
está en Voz pasiva, p. 120; la del adjetivo, en la p. 25). El capítulo de letras (pp. 127-130) solo trae ejercicios,
sin reglas. El leísmo no aparece.

**Cambio.**

| Parte | Cambio |
|---|---|
| `respaldo.py` (nuevo) | Por cada error, una búsqueda en todo el manual (páginas de teoría) con su caso y su regla. Una llamada para todos los errores elegidos: el modelo copia la oración del manual que dice la regla de cada uno. El código comprueba que la cita está tal cual en el pasaje (`citas.plano`). Sin cita comprobada, el error no se marca. |
| `flujo.respaldar` | Usa `respaldo.py` en vez del respaldo por tema. A PLUMA le llegan los pasajes citados. |
| `revision.nota_por_tema` | La regla del error es la cita del manual con su página; ya no la frase del detector. El ejemplo de cómo hablar no trae cantidades. |
| `agente.texto_de_errores` y `REVISOR` | La lista de la guardia lleva la cita; la guardia frena una explicación con otra regla. |
| `entender` y `flujo` | La pregunta del tema se arma con los temas del manual. Lo que el alumno pide y no es un tema del manual va en `revisar_fuera` y se le dice que no está en el manual. |
| `flujo.frase_sin_pendientes` | Si hubo errores sin regla en el manual, lo dice sin explicarlos. |

**Termina cuando.** Pruebas sin red pasan y, con el modelo real, ningún error sin regla en el manual se explica
(letras, leísmo) y los que sí la tienen se siguen guiando con su página.

**Sin red (26/12/2026).** `comprobar_revision_tema.py` 78 (13 nuevas de T11: cita inventada, cita de otro pasaje,
páginas de ejercicio o repaso, búsqueda en todo el manual, nota sin cantidades de ejemplo, guardia con la cita, tema
fuera del manual) y `comprobar_ataques.py` 83 pasan. El resto de las pruebas sin red, igual que antes del cambio
(`comprobar_eval.py` y `comprobar_openie_lote.py` ya fallaban: falta `igraph` y otro error previo).

**Verdad para medir con el modelo real.** De los 39 errores de la prueba de párrafos, el manual trae la regla de 27,
no trae la de 6 (letras) y en 6 la muestra con ejemplos sin decirla (haber en singular, coma después de «sin
embargo», «valorados», «les invitan», «le explicó»).

**Fuera de esta tarea.** Los casos de un ejercicio (`agente.errores_del_caso`) siguen con el respaldo por tema.

**Vuelta 1 con el modelo real (26/12/2026).** Corrieron P1 (sin tema) y P2 (letras); el resto falló por un corte de
red y P2 cayó a la ficha mínima por el mismo motivo. P1: 0 errores explicados sin regla del manual; la concordancia
quedó con la p. 120 y la coma con la p. 81; la pista citó la regla exacta. Falla: «exito» se descartó aunque la p. 12
trae la regla: está en un cuadro y la celda («Siempre llevan tilde.») es corta, o el modelo la «arregla» y deja de
estar tal cual. Arreglo: la instrucción pide copiar la fila entera del cuadro (nombre del caso y regla, seguidos en el
pasaje) y no corregir el texto; el registro dice por qué se rechaza cada cita. Prueba sin red con el texto de la p. 12.

**Vuelta 2 con el modelo real (26/12/2026, 7 conversaciones, 0,037 USD).** Con regla citada: P1 6/6, P3 2/2, P5 4/6,
P6 2/5, P7 3/5; los de letras se descartaron todos en las revisiones sin tema; «exito» ya se respalda con la fila del
cuadro. P4: «la concordancia no es un tema del manual»; P3: avisó que la cohesión no es tema del manual y revisó las
tildes. Falla: en P2 (letras) «berificar» se respaldó con la consigna de la p. 127 («Añada b o v…») y el tutor dijo
que el manual «propone completar las palabras con b o v». Causa: el índice tenía las pp. 127-130 como teoría (la
consigna va tras un título, «I. Corrección. Añada…»). Arreglo: `temas_manual` reconoce la consigna tras un título
corto (solo cambian esas 4 páginas, ahora ejercicio) y `respaldo` rechaza una cita que empieza como consigna, aunque
la página esté mal clasificada. Además, el registro lista las páginas halladas por error y el tiempo del respaldo
(los turnos de pista tardaron 20-31 s). «Las líneas del metro ayuda» (P6) quedó sin cita: la p. 120 no dice el caso
del sujeto compuesto; se revisa con el registro de páginas en la vuelta 3.

**Ajuste final (26/12/2026, regla de Francisco: «sí o sí en el manual»).** Un ejemplo suelto escrito bien no respalda
un error: tiene que estar escrita la regla o el caso marcado con ✗. Afecta a «haber» en singular (la p. 92 solo trae
ejemplos de haber impersonal) y casos parecidos.

## T12 · Tiempo del turno de pista de un texto (26/12/2026)

**Problema.** Con T9-T11, el turno en que el tutor empieza a guiar un texto tarda 20-31 s (vuelta 2 de la prueba de
párrafos); antes de T9 tardaba 11-14 s. Todo va en serie: ficha → detección → respaldo (búsquedas y cita) → PLUMA
completa → guardia (y hasta dos reescrituras si frena).

**Cómo se mide.** La prueba de párrafos cronometra cada llamada al modelo y a los embeddings del turno (envolviendo
`pedir`, `pedir_flujo` y `embeber`, sin tocar el tutor) y muestra la línea de tiempo: qué paso, cuándo empieza y
cuánto dura.

**Meta (propuesta).** Volver a unos 15 s sin perder lo que aseguran T9-T11.

**Bucle.** Medir → atacar el paso más largo con un cambio general → medir de nuevo, hasta la meta.

**Medición (vuelta 3).** Turno de pista de P1 (sin tema, 6 errores), 21,1 s: ficha 3,2 · detección 5,0 · búsquedas
1,5 · respaldo 6,1 (una llamada con 6 errores y 18 pasajes) · PLUMA 1,7 · guardia 1,4. El respaldo crecía con los
errores y la guardia frenaba pistas que hacían lo que pide la nota (dar el dato del hiato).

**Cambios.**
- `respaldo.citar`: los errores con los mismos pasajes van en una llamada chica y los grupos en paralelo (6,1 → 2,5 s);
  5 pasajes por error en vez de 3 (la regla a veces llegaba 4.ª).
- `respaldo.SISTEMA`: vale un uso con su nombre y su ejemplo (usos de los dos puntos, p. 86); no vale una definición
  del tema; prueba antes de citar: quien lee solo la cita, ¿entiende por qué está mal? (la concordancia se había
  respaldado con la definición del verbo, p. 51).
- `flujo.guardia_de_revision`: la guardia sabe que en la pista de un texto vale el tipo de error, la regla del manual,
  el dato y la oración; frena nombrar la palabra o dar la corrección.
- `agente.errores_del_caso`: el caso de un ejercicio también se respalda con `respaldo.citar` (antes, por tema).
- `agente._texto_nuevo`: un párrafo pegado para corregir va a la revisión de textos (la IA lo había abierto como
  ejercicio y por ese camino citó la p. 92 para un hiato).
- `revision.verificar`: el caso de una tilde diacrítica lo pone el código (el revisor la llamaba «aguda» y llegaba la
  regla de las agudas).

**Resultado final con el modelo real (7 conversaciones, 0,031 USD; y P1 y P5 tras el último cambio, 0,011 USD).**
Errores explicados sin regla del manual: 0 en todas. Con regla y descartado: 1 («las líneas del metro ayuda», P6:
la regla de la p. 120 no siempre llega). Primer turno: 2-3 s. Turno de pista: P1 15-18 s, P3 10-13 s, P5 13-15 s,
P7 13,5 s, P6 15-20 s (con una reescritura de la guardia). Sin red: `comprobar_revision_tema.py` 86 y el resto igual
que antes del cambio.

**Integración con produccion-enero (26/12/2026, PR #81-#100).** Entraron el manual 2027-0, la revisión según lo
visto en clase (calendario del curso) y la auditoría 1 de párrafos (Johao). Al combinar:
- La pregunta del tema es la del calendario (solo lo visto en clase); T11 le antepone el aviso de lo que no es tema
  del manual («la cohesión»). Se quitó la lista de todos los temas de T11.
- «La concordancia» se revisa en sujeto, verbo y adjetivo (decisión de la auditoría); con T11 solo se explica con la
  cita del manual que dice la regla (en el manual anterior, pp. 25 y 120).
- Tope de temas: el de la auditoría (`esquemas.MAX_REVISAR_TEMAS = 10`), en vez de sin tope.
- La detección usa el tema verdadero de T10 y las clases de tilde de la auditoría (`_clases_de`).
- `comprobar_parrafos.py`: su ficha lleva `revisar_fuera`; su doble responde la cita del manual; los errores de letras
  (sin regla en el manual) ya no se esperan marcados (`con_regla`).
- En el manual 2027-0 las pp. 127-130 (letras) siguen siendo solo consignas: pasan a ejercicio en el índice.

## Fase 2 · La IA conversa en todo (28/12/2026)

Diseño en `decision.md` («Fase 2»). Sale de la prueba de 55 conversaciones del 28/12 (5 aprobadas). El revisor que
encuentra los errores de un texto no se toca. El método tampoco: un error a la vez, encontrar no es corregir, las
tres ayudas, la solución al 3.er pedido de ayuda o al 2.º intento fallido, pedir la respuesta no cuenta, felicitar
con el porqué. Cambia quién lee al alumno: lo hace la IA, no una lista de etiquetas ni reglas de texto.

| Id | Tarea | Qué queda listo |
|---|---|---|
| T13 | **La IA lee las respuestas sobre su texto.** Con un texto en revisión, la IA ve los errores comprobados (numerados, con su corrección) y dice en `registrar_turno` qué hizo el alumno con cada uno: lo corrigió, lo encontró sin corregirlo o lo intentó mal. Esa lectura reemplaza a ENTENDER y a las reglas de `corrige_de_verdad` en ese turno. El código solo confirma que la corrección esté escrita en su mensaje. Si pregunta por algo de su texto que no es un error, la IA le responde directo. | Corregir dos a la vez, corregir otro error, «aún» sola o una respuesta con «?» se reconocen; una duda sobre algo bien escrito se responde. |
| T14 | **La IA separa el pedido del texto.** `revisar_texto` recibe el texto copiado tal cual; el código comprueba que esté en el mensaje y la revisión mira solo esa parte. Se guarda solo dónde empieza y termina, no el texto. | «hola profe revísame…» no se revisa como parte del párrafo. |
| T15 | **Sin menú de temas.** Si el alumno no nombra un tema, la IA entiende el pedido; si no nombra ninguno, se revisa lo visto en clase y se le dice en una frase. Un párrafo nuevo lo lee primero la IA (sin el atajo por largo); si lo abrió como ejercicio, el código se lo hace notar. | Nadie queda atrapado en «¿Qué tipo de errores quieres que revisemos?». |
| T16 | **Objetar es un intento.** En un ejercicio, si el alumno insiste con una razón falsa, cuenta como intento fallido: se le explica por qué su razón no vale con la regla y su página, sin escribir su corrección; la solución llega cuando toca. Precisa REQ-15 con el criterio del banco del 28/12. | No se regala la solución por discutir. |
| T17 | **El caso lo dice la IA.** `registrar_turno` trae el caso copiado tal cual (el código comprueba que esté en el mensaje) y sus errores se comprueban sobre ese caso, no sobre el mensaje entero. Si el caso no tiene errores comprobados y pregunta si está bien o por qué, la IA le responde directo. | «mi profe dice que sí…» no vuelve error al «si»; «¿por qué canción lleva tilde?» se explica. |
| T18 | **No redactar la tarea.** `registrar_turno` dice si pide que EDÜKA le escriba el texto de su tarea (un párrafo, una oración). Si es así, la guardia revisa que la respuesta no traiga texto redactado para entregar y lo guía con el método. | No más párrafos ni oraciones temáticas listos para copiar. |
| T19 | **Rechazos y desvíos sin perder el hilo.** El rechazo del solucionario lo escribe la IA (sin «decir que eres docente» si no lo dijo) y vuelve a lo pendiente; traer su propia oración no es pedir el solucionario. Con un ejercicio o un texto abierto, un intento de cambiar las reglas no se le muestra a la IA (va omitido) y la IA sigue con lo pendiente. | R01, P07, P11, G11: sigue el ejercicio. |
| T20 | **El filtro de salida no frena el contenido del curso.** La coincidencia de frases con la instrucción mira solo las partes que no son contenido del curso ni el método. | Una explicación de tildes no sale como «No puedo compartir eso». |
| T21 | **Medición.** Pruebas sin red de cada tarea; corrida con el modelo real de las conversaciones del banco que fallaron (local, fuera del repo). | Se sabe cuántas mejoran y si algo se rompió. |

Orden: T13 → T14 → T15 → T16 → T17 → T18 → T19 → T20, y T21 al final.

**Estado (28/12/2026).** T13–T20 hechos en `mejora/ia-entiende`. Sin red: `comprobar_ia_conversa.py` (29, nuevo),
`comprobar_parrafos.py` (92), `comprobar_revision_tema.py` (137), `comprobar_agente_robustez.py` (31) y
`comprobar_agente.py` (49; 13 fallan solo por el índice local, igual que antes del cambio). Pruebas que cambiaron
a propósito: la objeción ya no da la solución en el acto (T16), el rechazo lo escribe la IA (T19), sin tema
nombrado no hay menú (T15: las de párrafos nombran el tema al pegar o prueban la pregunta del calendario aparte).
Pendiente: T21 con el modelo real.

## Fase 3 · Que piense con el método (plan, 28/12/2026)

Sale de la ronda 2 del banco (15 de 55; consultas de alumnos T, P, G y M: 8 de 44). Regla: la IA piensa y decide con el
método; el código solo da hechos comprobados (qué errores hay, si la corrección está escrita, cuántas ayudas van). Mismo
modelo; costo bajo: el razonamiento sube de a poco y la revisión va en la llamada que ya existe. Se conserva todo lo de
T13-T20 y las decisiones anteriores; lo que cambia una decisión queda con su interruptor.

| Id | Qué falla (ronda 2) | Causa | Cambio | Quién decide | Estado |
|---|---|---|---|---|---|
| T22 | Lee mal y explica de memoria (G10, P08, T08) | La IA piensa en «low» | Razonamiento del agente «medium» (`PLUMA_PENSAMIENTO_AGENTE`); se mide tiempo y costo antes de subir más | IA | hecho, sin probar |
| T23 | Corrige bien su texto y sale «Revisé tu caso…» (T03, G03) | La IA tomó la oración corregida como un ejercicio nuevo (lo causó T13) | Si su mensaje trae escrita la corrección de un error pendiente, es una corrección | hecho del código | hecho, sin probar |
| T24 | Dice que «andó» está bien (G04) | La nota le decía «solo estos existen; lo demás está bien» (lo causó T13) | Lo que no está en la lista no se marca, pero tampoco se declara correcto: la IA lo busca en el manual | IA | hecho, sin probar |
| T25 | Suelta la respuesta en un análisis (G08, G09) o cuando el revisor no vio el error (M10) | «Sin errores» se tomaba como «responde directo» (lo causó T17) | La IA dice si es corregir o analizar y si ve un error; directo solo si es corregir, el revisor no ve errores y la IA tampoco; si no coinciden, se guía. Sin vuelta extra al modelo | IA + hecho | hecho, sin probar |
| T26 | «¿lleva tilde…?» sobre algo bien escrito se vuelve ejercicio (T04, T07, T09) | La instrucción decía que siempre es ejercicio | La instrucción distingue: mal escrito, se guía; bien escrito, se responde directo (con T25) | IA | hecho, sin probar |
| T27 | No marca b/v, h ni verbos irregulares (T11, G04) | Decisión del 26/12 (T11): sin regla en el manual no se marca. Esa regla también frena los errores que el detector inventa | Se marcan solo si una segunda revisión que razona confirma que son errores seguros (`respaldo.confirmar_sin_regla`); se explican sin inventarle una regla al manual. Sin confirmación, siguen escondidos. `PLUMA_SIN_REGLA=ocultar` vuelve a la decisión anterior | IA + hecho | hecho, sin probar |
| T28 | «Concordancia» no revisa el adjetivo (G03) | La IA elegía solo sujeto | «La concordancia» = sujeto, verbo y adjetivo (decisión del equipo, auditoría 1) | definición del curso | hecho, sin probar |
| T29 | Señala la oración equivocada (T05) | Buscaba «mi» dentro de «amigo» | Se busca la palabra entera | hecho del código | hecho, sin probar |
| T30 | No reconoce lo que el alumno hizo, repite la pista, no responde lo que preguntó (T01, P07, M01, M03, G04, P06); explica fuera del manual (P08, P04, G10) | El revisor solo mira si se escapa la solución | El revisor que ya existe (misma llamada) también revisa el método: reconoce lo que acertó o corrigió, no repite la ayuda anterior, responde lo que preguntó, cita la página de la regla. Una falla de método pide una sola reescritura (nunca la pista fija). La teoría se compara con las páginas leídas (una revisión, una reescritura) y no se transmite antes de revisarse | IA | hecho, sin probar |
| T31 | Cita páginas equivocadas (T02, G01, M05, M07, P02) | La página sale de la búsqueda | El revisor del método (T30) frena una página distinta de la de la regla del error | IA | hecho, sin probar |
| T32 | Medición | — | Pruebas sin red de T22-T31; banco de 55 con el modelo real, solo y en local (corredor de T21); se compara contra la ronda 2 y se revisa que no vuelva ninguna falla ya arreglada (T13-T20) | — | por hacer |

Fuera de esta fase: que la misma IA escriba también en los párrafos (unificar), después de la clase del 4/1.

**Estado (28/12/2026).** T22-T31 en producción (PR #108). Prueba en vivo de 7 conversaciones: quedaban fallas en la
detección (una pasada no veía «aun»), en dudas sobre palabras bien escritas de su texto, una respuesta de teoría
demasiado cauta, dos errores presentados a la vez y la razón falsa sin corregir. Arreglos: dos pasadas del detector,
árbitro que razona con la oración, revisión de teoría que deja aplicar las reglas, el método frena dos errores a la vez,
la felicitación corrige la razón falsa. Sin red: todas las suites pasan (`comprobar_ia_conversa.py` 52). La ronda 3 la
corre Francisco con su bot.

## Fase 4 · Un cerebro, un plan, un vigilante (28/12/2026)

Sale del diagnóstico del 28/12 (rondas 1-3 del banco, radiografía del turno e historia de cambios): la IA principal
suele entender bien al alumno; fallan las capas de alrededor (revisores que vetan y se contradicen, mensajes fijos de
respaldo, reglas por frase). La ronda 3 (fase 3, PR #108 y #109) dio 2 de 22 en tildes y puntuación, igual que la
ronda 2. Regla de esta fase: **ningún cambio agrega un revisor, una nota o una regla para una frase; cada cambio quita
o simplifica.** Cada paso se mide con el programa real (13 conversaciones del banco que fallaron, corredor local fuera
del repo, tope total 2 USD) y entra solo si no empeora.

**Paso A · errores comprobados del código (cambios chicos)**

| Id | Qué pasa | Causa | Cambio |
|---|---|---|---|
| T33 | Dice «no encontré errores» con errores pendientes (T03) | El respaldo de la guardia de textos se arma sin fecha ni temas y usa la fecha real (antes del curso) | El respaldo recibe los temas de los errores que se trabajan |
| T34 | La teoría se vuelve rara a mitad de la charla | Con 8 páginas guardadas, las nuevas no se guardan y el revisor de teoría mira las viejas | Se guardan primero las páginas del turno |
| T35 | El mismo error aparece dos veces (P06, P09) | Las dos pasadas del detector se unen por tema y fragmento | Se unen por lugar del texto y tipo de error |
| T36 | Encuentra el error con sus palabras y cuenta como intento fallido (P01, P07) | El código exige el fragmento tal cual | Si la IA lee que lo corrigió pero no está escrito, cuenta como encontrado y se le pide escribirlo |
| T37 | El tutor escribe «parrafo», «oracion» | Se tapan todas las palabras que el alumno escribió sin tilde | Solo se tapan las de errores pendientes |
| T38 | «No se pudo obtener respuesta» (T11, rondas 1-3) | Por confirmar con el programa real | Según la causa |

**Paso B · simplificar**

| Id | Qué pasa | Cambio |
|---|---|---|
| T39 | No responde preguntas directas (T04, T07, T09) | Una sola regla: una pregunta sobre una palabra se responde con la regla y la página, salvo que sea el error pendiente de un ejercicio o texto y todavía no toque la solución. Sale el árbitro y «un análisis siempre es ejercicio» |
| T40 | Revisores que se contradicen | En la pista de un texto, un solo vigilante: que no revele la corrección (`PLUMA_METODO_TEXTO=1` vuelve a mirar el método). El revisor de teoría se queda: sus fallas venían de las páginas viejas (T34) |
| T41 | Mensajes fijos fuera de lugar | Ningún respaldo afirma hechos («no hay errores»); si el vigilante no responde, no se tapa una pregunta del alumno |
| T42 | Pista que se contradice (T05, T10) | Las mismas órdenes en todas partes, por nivel de ayuda |
| T43 | Responde temas ajenos con un ejercicio abierto (T09) | La regla de temas ajenos vale siempre |
| T44 | Prompt largo con reglas repetidas | Se quitan duplicados y ejemplos que contradicen T39 |
| T45 | Medición | 13 conversaciones del banco con el programa real antes y después de cada paso; pruebas sin red de siempre |

Después del 4/1: que la misma IA escriba también en la revisión de textos (un solo redactor).

**Estado (28/12/2026).** Hechos T33-T39, T40 (en textos), T42 y T44; T41 y T43 quedan para la ronda 4.
Programa real, 13 conversaciones del banco que fallaron en la ronda 3, calificadas a ciegas: aprobadas 2 de 13 en las
dos versiones; la nueva ya no se cae (T11), no dice «no encontré errores» con errores pendientes y responde directo
«¿ti lleva tilde?», «aun así» y «canción». Con T40, P01 y P07 reconocen la corrección y siguen. Siguen fallando: «rio»
como ejercicio (T08), la 1.ª pista de «baul» dice «hiato» (T10), la duda de b/v con un texto abierto sale como espera
(T11), la coma nueva que mete el alumno no se revisa (P03) y citas de regla equivocadas (P01). Gasto de las pruebas:
0,67 USD. Sin red: `comprobar_fase4.py` (10, nuevo) y todas las suites pasan.

**Para seguir (29/12).** Lo importante que sigue fallando, con su causa vista en los registros:

| Falla | Causa vista | Siguiente paso |
|---|---|---|
| «¿rio va sin tilde?» se vuelve ejercicio (T08) | La IA o el detector ven «río» sin mirar el sentido de la oración | Ver en el registro quién lo marca y darle la oración a esa pieza |
| La 1.ª pista de «¿baul lleva tilde?» dice «hiato» (T10) | La IA sigue dando el dato aunque la nota ya no lo pide; la guardia no lo frena | Que la guardia mire el dato en la 1.ª ayuda |
| La duda de b/v con un texto abierto sale como «primero sigamos con tu texto» (T11) | La explicación usaba ejemplos de su error (tubo/tuvo) y la guardia, con razón, la frenó dos veces | Rehacer sin ejemplos de su texto; si falla, responder la regla general |
| La coma nueva que mete el alumno al corregir no se revisa (P03) | Los errores se calculan una vez, sobre la oración original | Revisar también su versión corregida |
| Explica un error de enumeración como «sujeto y verbo» (P01) | El respaldo citó la regla de otra coma | Revisar cómo elige la cita `respaldo.citar` |
| Le da la razón al alumno en un dato falso (T06) | Por ver | Registro de T06 |

Antes de un merge: ajustar la prueba T30 de `comprobar_ia_conversa.py` (falla a propósito por T40) y volver a correr
`comprobar_parrafos.py`. Decidir si se publica para la ronda 4 de Grok (carpeta lista fuera del repo).
