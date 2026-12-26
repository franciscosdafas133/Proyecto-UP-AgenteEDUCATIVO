# Rúbrica de las preguntas nuevas del quiz

Las preguntas nuevas amplían el banco que salió de los solucionarios. Las redacta Claude a mano, sin llamar al modelo del tutor. Se guardan en `Solucionarios/_quiz/_nuevas/<tema>.txt`, fuera de git, y entran al banco con `importar_solucionarios.py`.

## Qué debe cumplir cada pregunta

1. **Se resuelve con el manual.** Cada grupo cita la página del PDF donde está la regla. Si la regla no está en el manual, la pregunta no entra.
2. **Tiene una sola respuesta defendible.** Si hay varias correctas, todas van en la clave. Si el caso es discutible, se cambia la oración.
3. **La consigna pide solo lo que el quiz corrige.** Nada de subrayar en un campo de texto, ni de mirar tablas o colores.
4. **Usa los términos del curso:** «pretérito indefinido», «condicional», «MD (Ap.)», «segunda forma de la voz pasiva».
5. **No copia.** La oración es original. El programa rechaza lo que se parece 80 % o más a una oración del solucionario o a otra pregunta nueva con la misma consigna.
6. **Explica.** Una frase dice por qué la respuesta es esa y cita la página: «(manual, p. 38)».
7. **No usa** el cierre del párrafo ni las lecturas antiguas, que cambian en el manual 2027-0, ni preguntas de las pruebas de entrada y salida.

## Cómo se escribe la respuesta en cada formato

| Formato | Respuesta | Ejemplo |
|---|---|---|
| `marcar` | Solo las palabras pedidas. Una locución o un nombre propio se marca completo. | «El *perro* ladra» |
| `texto` con selector | Clases cerradas del manual, siempre con todas sus opciones. | Clase: ordinal |
| `texto` escrito | La forma exacta; las variantes válidas también cuentan. | compusiera / compusiese |
| `normativa` | El fragmento mínimo que está mal y su reemplazo. Sin error: CORRECTA en los dos campos. | «media» → «medio» |
| `eleccion` | Una correcta y distractores que responden a errores reales. | haya / halla / aya |
| `conjunciones` | Todas las conjunciones que admiten el sentido y la puntuación. | pero / mas / aunque |
| `puntuacion` | Todos los signos que faltan. Los optativos se aceptan con y sin signo. | «Ayer [,?] llovió» |
| `proposiciones` | Coordinadas: las dos, con el nexo fuera. Subordinada: solo ella, con el nexo dentro. | «(Vino) y (se fue)» |
| `sintaxis` | Límite S/P, P/S, ST/P u OU – P, y las siglas del primer nivel. Vale en cualquier palabra del tramo. | «{La}MD {casa}N \|S/P\|…» |
| `redaccion` | Sin clave: se califica con la rúbrica del párrafo o la del correo. | |

## Qué comprueba el programa

`python preguntas_nuevas.py` revisa que cada pregunta pase la validación del quiz y la auditoría, que su propia clave obtenga nota completa, que una respuesta vacía obtenga cero, que el análisis tenga núcleo en el sujeto y en el predicado, y que no repita otra. Si hay un problema, el importador se detiene.

El formato del archivo está explicado al inicio de `preguntas_nuevas.py`.
