# Plan: ejercicios prácticos, evaluación sin opción múltiple y foto del texto

**Estado:** v9, 5/12/2026. Decisiones cerradas, salvo el temario de cada evaluación, que se le consultará a la docente. Implementado el 5/12 (PR #26); pendientes en la descripción del PR: migraciones, revisión del banco por la docente, umbral y temarios. Referencias de formato: «Práctica de rezagados 2025-2» y los solucionarios del curso.

## 1. Contexto

- **No es un piloto: es un producto** que se va a escalar a **más de 240 estudiantes**.
- El curso es **práctico**. La teoría no desaparece, pero se pregunta menos.
- La docente no quiere que los alumnos estudien con exámenes pasados (se mecanizan). Busca que **demuestren dominio** del tema.
- La **opción múltiple sale del quiz**: el curso no evalúa así.

## 2. Decisiones ya tomadas

| Tema | Decisión |
|---|---|
| Teoría y práctica | Pesa la práctica. Se reducen las preguntas de teoría; no se eliminan. |
| Opción múltiple | Sale la opción múltiple genérica (A/B/C) del quiz actual. Se mantienen los formatos de elección **que trae el solucionario** («marque con un aspa la alternativa…», homófonas «rebeló / reveló»), tal como están ahí. |
| Ejercicios propios | EDÜKA genera ejercicios del tema pedido, **los resuelve y comprueba su respuesta** como se corrige ese tema en el curso. Van en el quiz, los retos del chat y la práctica. |
| Banco | Ya no se generan 500 ejercicios. La **base son los 22 bancos de la práctica paso a paso** que ya existen, adaptados y ampliados a los formatos del plan (4·A). Los solucionarios sirven de modelo y de prueba. |
| Siglas de los solucionarios | Gemini lee la alineación de las siglas a partir de una imagen de cada página. |
| Contenido del manual | Las **reglas y la gramática salen solo del manual**. Las oraciones de los ejercicios pueden tratar cualquier situación (por ejemplo, fútbol o una noticia). |
| Niveles | Se mantienen los niveles 1-2-3 de los retos. |
| Puntaje | Hay puntaje parcial. Una falta de ortografía en una respuesta escrita descuenta parte del puntaje de esa pregunta; el porcentaje lo propone el plan (sección 4·B). |
| Corrección del quiz | **Al final**: cuánto sacó, en qué se equivocó y cuáles eran las respuestas correctas. |
| Estructura del quiz | Depende de lo que el alumno quiera practicar: «para mi parcial» o «para mi final» → **8 secciones, 20 puntos**; un tema → 7 u 8 preguntas; dos temas → 6; tres o más → 8. Tiempo según la cantidad de preguntas (4·B). |
| Temario de cada evaluación | **Pendiente: se le pregunta a la docente.** Hasta entonces, «para mi parcial/final» arma un quiz con todos los temas. |
| Correo y lecturas | Correo entra en el quiz y en el banco con las consignas del solucionario 21. Lecturas no tiene solucionario: se queda solo en la práctica paso a paso, como hoy. |
| Palabras sin sigla | Se califica **solo lo que pide la consigna**; las palabras que no pide quedan sin sigla (4·C). |
| Prueba del umbral | Autorizada: yo armo y marco las 150 preguntas; el responsable o la docente revisan unas 20. |
| Señalar en la oración | Cualquier función. Debajo de cada palabra, un **desplegable con las siglas tal como las usa el solucionario** (N para el núcleo; lista en 4·C). También se marca el límite S/P. Vale cualquier respuesta correcta según el material. |
| Revisión del banco | La docente revisa el banco. |
| Tiempo del quiz | El alumno **elige entre opciones de tiempo**, que se ajustan a la cantidad de preguntas (propuesta en 4·B). Puede **pausar** y retomar. |
| Foto: archivos | **JPEG y PDF**. |
| Panel: tipos de error | Los 11 que ya existen (`etiquetar.py`): Acentuación, Puntuación, Ortografía de letras, Concordancia, Categorías gramaticales, Nexos y conectores, Análisis sintáctico, Voz pasiva, Párrafo y oración, Registro formal, Otro. |
| Solucionarios | Los 22 solucionarios del curso son **clave** para plantear ejercicios. Viven **solo en local**: `Solucionarios/` está en `.gitignore` (sección 7). |
| Retos del chat | Siguen como están hoy. |
| Siglas | Se incluyen todas: N, NS, NP, MD, MI, Ap., OD, OI, C, PS, PO, S/P, P/S, ST/P. |
| Pregunta de lenguaje fuera del manual | Ya no se responde «No tengo soporte». EDÜKA responde: «Ese tema no está en el material del curso. Si quieres profundizarlo, consúltalo con tu docente.» No responde la pregunta (opción a). La RAE se sigue usando para el significado de palabras. |
| Ejercicio resuelto a mano | EDÜKA lee el enunciado y las respuestas del alumno, resuelve el ejercicio por su cuenta y corrige comparando. |
| Dispositivo | Principalmente computadora. |
| Foto | Se **carga un archivo** (no se toma en el momento). Una sola página. A mano. Se revisa **cualquier contenido**: párrafo, oraciones o un ejercicio resuelto a mano. |
| Confirmación de la foto | Con **botones**. El alumno puede editar lo leído, aunque así arregle sus propias faltas. |
| Foto ilegible | EDÜKA pide otra foto. |
| Foto y docente | La docente no ve la foto. Ve métricas de uso: fotos subidas; leídas bien a la primera, corregidas o ilegibles; errores por tema y tipo (4·D). |
| Panel docente | Resultados de los formatos nuevos **por tema y por tipo de error**. No por alumno (los datos están anonimizados). |
| Umbral 0,67 | Se prueba con unas 150 preguntas de todo tipo, ejercitando todas las funciones, y se ajusta si hace falta. |
| Escala y costo | La escala a más de 240 estudiantes va en un **plan aparte**. El costo de Vertex no es una restricción. |

## 3. Referencia de formato: Práctica de rezagados 2025-2

Ocho secciones, 20 puntos en total. Así se trasladaría cada una a EDÜKA:

| # | Sección (puntaje) | Qué hace el alumno | Interacción en EDÜKA | Cómo se corrige |
|---|---|---|---|---|
| I | Análisis de sujeto y predicado (3; 1 por oración) | Escribe siglas bajo las palabras (MD, NS, NP, C, PS, OD, OI, MI) y señala si el sujeto es tácito o la oración es unimembre | Desplegable de siglas bajo cada palabra, marca del límite S/P y casillas «sujeto tácito» y «unimembre» | Compara cada sigla con la clave; puntaje parcial por sigla correcta |
| II | Puntuación (3) | Coloca comas, punto y coma y dos puntos | Puntos de inserción entre palabras donde elige el signo | Compara signo y posición con la clave |
| III | Proposiciones entre paréntesis (2) | Delimita cuatro proposiciones en un texto | Marca inicio y fin de cada proposición sobre el texto | Compara los límites con la clave |
| IV | Completar con conjunciones (2) | Escribe la conjunción en el espacio | Campo de texto en el espacio | Lista de respuestas aceptadas; las tildes se revisan con la verificación que ya existe |
| V | Adjetivos y sustantivo modificado (3) | Identifica adjetivos y los pasa a una tabla con su sustantivo | Tocar la palabra en el texto y elegir a cuál modifica, o llenar la tabla | Compara pares (adjetivo, sustantivo) con la clave |
| VI | Adverbios y palabra modificada (2; 0,5 cada uno) | Igual que V, con adverbios | Igual que V | Igual que V |
| VII | Corrección normativa (2) | Escribe el error y su corrección en una tabla | Tabla error / corrección | Compara con la clave; acepta correcciones equivalentes |
| VIII | Párrafo analizante con requisitos (3) | Redacta 5-6 oraciones sobre un texto, con requisitos (hiato acentual, adjetivo en grado positivo, subrayados) | Texto libre o foto del texto a mano | Rúbrica de 3 criterios de la práctica: comprensión y estructura, requisitos, errores vistos en clase. Las tildes, con la verificación existente |

## 4. Funciones

### A · Ejercicios propios y banco ampliado

**Hoy:** el quiz y los retos sacan las preguntas de los pasajes del manual que encuentra la búsqueda, y se generan en cada pedido.

**Propuesta:** un **banco ampliado por tema y por formato**, generado de antemano.
1. Para cada tema y cada formato de la sección 3, EDÜKA genera muchos ejercicios con su clave.
2. Cada ejercicio se **resuelve otra vez sin ver la clave**. Si las dos respuestas no coinciden, se descarta.
3. Donde el código puede aplicar la regla (tildes, algunas normas), también la comprueba.
4. El banco se guarda como los bancos de la práctica, en «borrador», para que la docente pueda revisarlo.
5. Al pedir un quiz, EDÜKA **elige** del banco según lo que pidió el alumno. Solo genera en el momento si al banco le falta ese tema o formato.

**Ventajas:** menos llamadas al modelo, respuesta más rápida y ejercicios que se pueden revisar antes.

**Base del banco: los 22 bancos de la práctica paso a paso.**

Hoy cada banco tiene **7 ítems** (3 casos con su comprobación y un cierre): 154 en total. Con eso, un quiz de un tema (7 u 8 preguntas) se repetiría desde el segundo intento.

1. **Adaptar:** cada ítem se pasa a los formatos de su tema (tabla de 4·B). Por ejemplo, el caso «media pelada» se vuelve un ítem de corrección normativa (error → corrección).
2. **Ampliar:** cada banco llega a unos **15 ítems** en los formatos de su tema (unos 330 en total), para que un alumno pueda hacer dos quizzes del mismo tema sin repetir. Los ítems nuevos siguen como modelo los ejercicios del solucionario y pasan por la comprobación de los pasos 2 y 3 de arriba.
3. Los solucionarios también sirven para la **prueba de confianza** (7.3) y como fuente de oraciones si hace falta.
4. Todo queda en «borrador» hasta que la docente lo revise.

**Riesgo:** el modelo puede repetir el mismo error dos veces. Se mide con la prueba de confianza de los solucionarios (7.3) y con la revisión de la docente.

### B · Quiz sin opción múltiple

**Tamaño según lo que pide el alumno (propuesta para los casos que no definiste):**

| Pedido del alumno | Preguntas |
|---|---|
| «Quiero practicar para mi parcial» / «para mi final» | 8 secciones, 20 puntos, con los temas que entran en esa evaluación (duda 1) |
| Un tema | 7 u 8 preguntas |
| Dos temas | 6 preguntas (3 por tema) |
| Tres o más temas | 8 preguntas repartidas entre los temas |
- Puntaje parcial por ítem. Resultado al final: puntaje, errores y respuestas correctas.
- El alumno elige el tiempo entre opciones que dependen de la cantidad de preguntas. Puede pausar y retomar; durante la pausa el tiempo no corre.

**Opciones de tiempo (propuesta).** Se ajustan a la cantidad de preguntas. Toma como base el examen: 100 minutos para 20 puntos.
- Parcial o final (8 secciones, 20 puntos): **60, 100 o 150 minutos**.
- Los demás: **2, 3 o 5 minutos por pregunta**, redondeado a 5 minutos. Con 8 preguntas: 15, 25 o 40 minutos; con 6: 15, 20 o 30.
- Si una pregunta es de redacción (párrafo), suma 15 minutos a cada opción.

**Descuento por ortografía (propuesta; lo dejaste a mi criterio):**
- Cada falta de ortografía verificada en una respuesta escrita descuenta el **25 %** del puntaje de esa pregunta.
- Tope: **50 %** de la pregunta. Así, una respuesta correcta en contenido nunca vale menos de la mitad.
- Solo cuentan las faltas que el código puede verificar (como las tildes), para no descontar por un error inventado.
- En el párrafo (sección VIII), la ortografía ya tiene su propio criterio en la rúbrica: no se descuenta dos veces.

**Formatos por tema: las consignas reales de los solucionarios.** El quiz y el banco usan estas consignas, no formatos inventados:

| Tema | Consignas del solucionario |
|---|---|
| Estructura textual (1) | Contar párrafos y oraciones; idea principal; identificar errores de un párrafo (sin oración temática, sin unidad temática, sin punto y seguido); reescribirlo; colocar punto y seguido y mayúscula; decidir si un enunciado es oración completa; redactar un párrafo con planificación |
| Acentuación (2) | Clasificar palabras (aguda, grave, esdrújula, sobresdrújula, monosílabo) y tildar; tildar textos; separar sílabas e indicar diptongo, hiato o triptongo; tilde diacrítica; palabras compuestas |
| Sustantivo (3) | Subrayar sustantivos; escribir oraciones con plurales; párrafo con sustantivos subrayados |
| Adjetivo (4) | Reconocer adjetivos y el sustantivo que modifican; clase de numeral; grado; oraciones con grados; corregir normativa; párrafo |
| Artículo (5) | Reconocer artículos y contracciones; género, artículo y plural; párrafo con requisitos |
| Adverbio (6) | Reconocer, clasificar y decir qué categoría modifica; locuciones adverbiales; corregir normativa; párrafo |
| Pronombres (7) | Identificar por clase; clase y función; «que» relativo; función de «qué»; corregir; párrafo |
| Verbo (8) | Reconocer; persona y número; modo; conjugar según accidentes (tabla); tabla de accidentes; irregulares; completar con la conjugación; corregir conjugaciones |
| Verboides (9) | Tabla de los tres verboides; reconocerlos; corregir el gerundio; párrafo |
| Nexos (10) | Identificar y clasificar conjunciones; completar con la conjunción y su clase; porque / por que / por qué / porqué; preposiciones; queísmo y dequeísmo; normativa; párrafo |
| Coma (11); punto y coma y dos puntos (12) | Colocar signos según la norma indicada; colocar signos; párrafo con requisitos; correo |
| Oración, proposición, locución (13) | Simple o compuesta; encerrar proposiciones ( ); oraciones [ ] y proposiciones ( ); transformar simples en compuestas; clasificar locuciones; bimembre o unimembre |
| Sujeto, predicado I-III, voz pasiva (14-18) | Análisis con siglas; corregir errores sintácticos (concordancia, la/le/lo); oraciones con una estructura dada (p. ej. MD + N + MI); preguntas para las circunstancias; activa → pasiva (1.ª y 2.ª forma); función de «se»; reescribir un párrafo en pasiva |
| Ortografía I y II (19-20) | Completar letras (b/v, c/s/z/x, g/j, h, y/ll/i); homófonas: elegir la palabra correcta en la oración |
| Correo formal (21) | Identificar los problemas de un correo y corregirlo; redactar un correo |
| Repaso (23) | Mezcla de todo; incluye «marque con un aspa (X) la alternativa…», que se mantiene tal como está |

### C · Interacción en la oración

Componente para elegir siglas bajo las palabras (I), insertar signos (II), delimitar proposiciones (III) y relacionar palabras (V, VI). Pensado para computadora.

**Siglas del desplegable** (de los solucionarios 13-18 y 23, con su frecuencia):

| Sigla | Significado | Veces |
|---|---|---|
| N | Núcleo (del sujeto y del predicado) | 512 |
| C | Circunstancial | 238 |
| MD | Modificador directo (sin preposición) | 236 |
| S/P · P/S | Límite entre sujeto y predicado (según cuál va primero) | 338 |
| OD | Objeto directo | 150 |
| OI | Objeto indirecto | 95 |
| ST/P | Sujeto tácito | 75 |
| MI | Modificador indirecto (con preposición) | 73 |
| PS | Predicativo subjetivo | 41 |
| OU – P | Oración unimembre | 40 |
| MP | Marca de pasiva («se» de la pasiva) | 27 |
| PO | Predicativo objetivo | 20 |
| A | Agente (voz pasiva) | 19 |
| MD (Ap.) | Aposición | 19 |
| M.Imp. | Marca de impersonalidad («se» impersonal) | 12 |
| MI (c.c.) | Construcción comparativa | 4 |

**Decidido:** se usan como en el solucionario, con N para los dos núcleos (NS y NP solo aparecen en la práctica de rezagados).

**Cómo funciona el análisis sintáctico (I), según lo que describiste:**
1. Se muestra la oración. La consigna dice qué se pide (por ejemplo, «Señala el sujeto y el predicado; en el sujeto, marca el núcleo y su modificador directo»).
2. **Paso 1:** el alumno separa el sujeto y el predicado (marca S/P o P/S, o indica que el sujeto es tácito o que la oración es unimembre).
3. **Paso 2:** debajo de cada parte aparecen desplegables con las siglas. El alumno elige la sigla de los elementos que pide la consigna: en el sujeto (N, MD, MI…) y en el predicado (N, OD, OI, C, PS, PO, A, MP…).
4. Las palabras que la consigna no pide etiquetar quedan sin sigla. Ejemplo del solucionario de Predicado I: en «La lluvia ha destruido **completamente** el sembrío», la consigna pide solo el núcleo y el objeto directo, así que «completamente» no lleva sigla (en ejercicios posteriores sí se marca como C).
5. **Calificación:** solo cuentan las siglas que pide la consigna. Si el alumno pone una sigla en una palabra que no se pedía, no suma ni resta.

### D · Foto del texto a mano

**Flujo:**
1. El alumno carga un archivo JPEG o un PDF de una página.
2. El navegador la reduce y comprime.
3. Gemini transcribe literal, sin corregir, y marca lo ilegible. Si no puede leerla, EDÜKA pide otra.
4. EDÜKA muestra la transcripción con dos botones: «Sí, es lo que escribí» y «Corregir la lectura» (editable).
5. Con el texto confirmado, EDÜKA revisa el contenido: párrafo, oraciones u otros ejercicios.

**Sin ocupar espacio:**
- La imagen solo viaja en la petición y se descarta al terminar la lectura.
- No se guarda en la base, ni en el disco, ni en el historial.

**Métricas para la docente (sin fotos; confirmadas por el responsable).** Como la docente no ve las fotos, el panel le muestra solo números sobre su uso:
- cuántas fotos se subieron en la semana;
- de esas, cuántas se leyeron bien a la primera (el alumno pulsó «Sí, es lo que escribí»), cuántas tuvo que corregir y cuántas fueron ilegibles;
- qué errores se encontraron en los textos de las fotos, por tema y por tipo.

El segundo dato dice si la lectura de letra a mano funciona: si muchos alumnos corrigen la lectura, hay que mejorarla.

### E · Prueba del umbral

**Qué es.** Cuando el alumno pregunta, EDÜKA busca la página del manual más parecida a la pregunta y le da un puntaje de parecido entre 0 y 1. Si ese puntaje es de 0,67 o más, responde con el manual. Si es menor, dice que el tema está fuera del material.

**El problema.** El 0,67 se fijó el 2/12 con pocas preguntas.
- Si es **muy alto**, EDÜKA rechaza preguntas que sí están en el manual (pasó con «gracias», que ya se corrigió aparte).
- Si es **muy bajo**, EDÜKA responde preguntas que no están en el manual y puede inventar.

**La prueba.**
1. Se arman unas 150 preguntas variadas: de los 21 temas, ejercicios, temas fuera del curso, saludos, pedidos de quiz y foto.
2. A cada una se le pone de antemano la respuesta correcta: «está en el manual» o «no está». Para eso se busca en el manual.
3. Se mide cuántas veces EDÜKA acierta con 0,67 y con otros valores (0,60; 0,63; 0,70…).
4. Se propone el valor que menos se equivoca. El responsable decide si se cambia.

### F · Panel docente

Resultados de los formatos nuevos por tema y por tipo de error, con datos anonimizados.

### G · Escala

Va en un **plan aparte**. Dato para ese plan: hoy cada servidor atiende como máximo 2 respuestas de chat a la vez y 6 de práctica.

## 5. Orden propuesto (a confirmar)

| # | Qué | Por qué |
|---|---|---|
| 1 | A · banco ampliado, resuelto y comprobado | Es la base del quiz nuevo y de los retos |
| 2 | B · quiz sin opción múltiple, con los formatos de texto (IV, VII, V/VI en tabla) | Reemplaza la opción múltiple con lo que ya se puede corregir |
| 3 | C · interacción en la oración (I, II, III) | Lo más parecido al examen; requiere un componente nuevo |
| 4 | D · foto del texto a mano | Reutiliza la revisión verificada |
| En paralelo | E · prueba del umbral | No depende de lo demás |
| Con cada función | F · panel | Cada formato nuevo trae su métrica |
| Plan aparte | G · escala a más de 240 estudiantes | Lo decide el responsable después |

## 6. Validación

Mismo método que las correcciones del 4/12:
- pruebas sin red que primero fallan y después pasan;
- medición contra el modelo real con criterio numérico;
- prueba en la app con capturas.

## 7. Material recibido y cómo se usa

- **Práctica de rezagados 2025-2 (sol.)**: modelo del quiz general (8 secciones, 20 puntos).
- **Solucionarios** (`Solucionarios/`, solo en local): 22 Word, del 1 al 23 (no hay 22, «Lecturas»). Cada uno trae la teoría del capítulo, los ejercicios y sus respuestas. El texto, con las marcas conservadas, está en `Solucionarios/_texto/` (extraído con `extraer_solucionarios.py`).

### 7.1 Cómo marcan las respuestas

| Marca | Qué significa | Ejemplo |
|---|---|---|
| Texto en color dentro de la oración | Lo que el alumno agrega (tilde, signo, letra, palabra) | «fen**ó**meno», «Luz**,** agua**,**…», «De**b**es» |
| Resaltado | Palabra que el alumno identifica o elige | sustantivos, adverbios, «se ⟦rebeló⟧ / reveló» |
| Tachado + línea siguiente | Error y su corrección | «~~obtenimos~~ → obtuvimos» |
| Siglas en una línea aparte, alineadas con espacios | Análisis sintáctico | «MD N MI» bajo «El dueño de la casa» |
| `a/b/c` | Respuestas alternativas aceptadas | «conque/así que/de modo que» |
| `[,]` | Signo opcional | «Ahora[,] ninguna…» |
| «CORRECTA» | La oración no tiene error | queísmo, ítem 3 |
| Tabla «Planificación» + texto | Respuesta modelo de un párrafo | idea principal, ideas secundarias, cierre |

### 7.2 Qué se puede usar y qué no

Unas 1.800 líneas con respuesta marcada:

| Tipo de clave | Líneas | ¿Se extrae sola? |
|---|---|---|
| En la oración (tildes, signos, letras, completar, conjugar, proposiciones) | ~1.060 | **Sí, exacta.** Es el grupo más confiable. |
| Identificación resaltada | ~440 | **A medias:** marca la palabra, pero no escribe la clase, la función ni a qué palabra modifica, aunque la consigna lo pide. En «Pronombres indefinidos» el resaltado abarca frases enteras: ahí no sirve. |
| Siglas de sintaxis | ~230 | **No de forma segura:** se ubican con espacios bajo las palabras, y al leer el Word se pierde a qué palabra va cada sigla. Se resuelve con Gemini leyendo la alineación desde una imagen de la página. |
| Error → corrección | ~90 | **Sí.** |
| Textos modelo (párrafos, correos) | ~11 | Sirven como ejemplo de rúbrica, no como clave. |

### 7.3 Cómo se usan en el plan

1. **Formatos:** el quiz y el banco usan las consignas reales de cada tema (tabla de 4·B).
2. **Ejemplos para generar:** al armar el banco ampliado, EDÜKA recibe ejercicios del solucionario del tema como modelo. Genera ejercicios **nuevos**; no los copia.
3. **Prueba de «resolver y comprobar»:** EDÜKA resuelve los ejercicios con clave exacta (unos 1.150) **sin ver la clave** y se mide su acierto por tema. Donde acierte poco, la docente revisa sí o sí antes de usar esos ejercicios.
4. **Reglas de corrección:** se adoptan las del curso: respuestas alternativas, signos opcionales y «CORRECTA».

## 8. Dudas que quedan

1. **Temario de cada evaluación** (parcial, final y prácticas calificadas): se le consultará a la docente.

Lo demás está decidido. Las propuestas que tomé por delegación se pueden ajustar cuando quieras: tamaño del quiz por cantidad de temas, opciones de tiempo, descuento por ortografía, 15 ítems por banco y calificar solo lo que pide la consigna.
