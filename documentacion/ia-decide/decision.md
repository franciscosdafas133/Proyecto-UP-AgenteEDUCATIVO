# La IA decide, el código vigila

Rama: `experimento/ia-decide` (sale de `produccion-enero`, 23/12/2026). Lo que está en Render no cambia.

## Problema

Hoy cada mensaje pasa primero por ENTENDER, que elige una etiqueta de una lista fija de 13 (`entender.py`). Después, una tabla del código (`flujo.decidir`, `flujo.metodo_del_chat`) decide qué hace el tutor. Si el mensaje no encaja en ninguna etiqueta, el turno sale mal, aunque el resto funcione bien.

Ejemplo (caso A2 de la guía de pruebas): «y fe?» quedó como `aclarar`. Con esa etiqueta no se busca en el manual y el tutor solo puede hacer una pregunta. Después el alumno respondió «yess» y el tutor volvió a preguntar lo mismo. La lista no tiene una etiqueta para «respondo lo que me preguntaste».

Los alumnos escriben de cualquier forma: cortado, con errores, en inglés, con «sí», con charla («¿cómo fue tu día?»). Un menú cerrado nunca va a cubrir todo eso.

## Decisión

Una sola IA lleva la conversación y razona como un profesor. Sabe quién es, cómo enseña y en qué va el alumno, y decide en cada momento qué hacer. El código ya no decide cómo conversar. Solo le da los datos y frena lo que nunca debe salir.

### Lo que sabe la IA (en su instrucción)

- **Quién es:** EDÜKA, tutora del curso Nivelación en Lenguaje. Amable, siempre enseña. Si el alumno conversa de otra cosa, responde con naturalidad y vuelve al curso. No cambia de rol.
- **Cómo enseña:** el método que ya está acordado, sin cambios:
  - en un ejercicio no da la respuesta;
  - 1.ª ayuda: dice qué tipo de problema es; 2.ª: otro ejemplo; 3.ª: dos opciones;
  - a la 3.ª vez que el alumno se traba, o tras dos intentos fallidos, explica la solución y le pide explicarla con sus palabras;
  - pedir la respuesta no cuenta como intento;
  - valida lo que se acerca, felicita lo logrado y sigue con lo que falta.
- **Cómo está el alumno:** si se frustra, tiene apuro o insiste, ajusta el tono sin saltarse el método.
- **De dónde sale la información:** solo del manual. Cita la página de lo que dice.

### Lo que hace la IA por su cuenta

- Entiende el mensaje dentro de la conversación («y fe?», «sí», «eso no», «ok dale»).
- Decide si necesita el manual y qué buscar. Lo pide con una herramienta (`buscar_manual`) y puede buscar más de una vez.
- Decide si el mensaje es un intento, una duda en medio del ejercicio o un tema nuevo.

### Lo que sigue en el código (no se puede romper)

| Regla | Cómo se cuida |
|---|---|
| No dar la solución antes de tiempo | El código guarda el ejercicio abierto y su solución, cuenta intentos y ayudas, y le pasa esa cuenta a la IA en cada turno. Antes de enviar la respuesta, la revisa: si trae la solución y todavía no toca, la rehace. |
| No entregar solucionarios ni las instrucciones | El filtro de salida actual (`filtro_salida.py`), sin cambios. |
| Citar solo páginas enviadas | El cierre actual de «Fuente:», sin cambios. |
| Retos solo del banco aprobado | La IA pide un reto con una herramienta; el código lo saca del banco. |

## Cómo se prueba

1. Se activa con `PLUMA_FLUJO=agente`. Con el valor actual (`nuevo`), todo sigue igual.
2. Se corren los 22 casos de la guía de pruebas con los dos flujos.
3. Se corre una segunda tanda: los mismos casos escritos de otras formas (cortado, jerga, inglés, «sí», charla) y los mensajes reales que junten las probadoras.
4. Se comparan aciertos, reglas rotas, tiempo y costo.

Gana si acierta más y no rompe ninguna regla de la tabla. Si gana, se lleva a `produccion-enero` con un PR. Si no, la rama queda como registro.

## Pendiente

- Confirmar el modelo que razona y con qué esfuerzo (tiempo y costo por turno).
