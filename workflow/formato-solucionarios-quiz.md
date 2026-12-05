# Formato para pasar los solucionarios al quiz

Instrucciones para la IA que convierte cada solucionario (Word) en ejercicios de quiz. Copia este documento entero junto con el Word.

## Tarea

Recibes un solucionario del curso Nivelación en Lenguaje. Tiene teoría, ejercicios y sus respuestas. En el Word, las respuestas están marcadas así:

- **texto en color:** lo que escribe o agrega el alumno;
- **resaltado:** lo que el alumno identifica;
- **tachado:** el error; la corrección va en la línea siguiente;
- `a/b`: respuestas alternativas; `[,]`: signo opcional; «CORRECTA»: no hay error.

Convierte **cada ejercicio con respuesta** en un objeto JSON con el formato de abajo. Devuelve solo un arreglo JSON válido, sin texto antes ni después.

## Reglas

1. Copia el texto del ejercicio y la respuesta **tal como están en el solucionario**. No inventes ejercicios, no cambies respuestas y no corrijas al solucionario.
2. Ignora la teoría y los ejemplos que no son ejercicios.
3. Un objeto por pregunta. Si un ejercicio tiene incisos independientes (a, b, c…), cada inciso es un objeto.
4. Si no se entiende cuál es la respuesta, igual incluye el ejercicio con `"dudoso": true` y explica por qué en `"nota"`.
5. Conserva tildes, mayúsculas y signos. Codificación UTF-8.
6. **No cuentes palabras ni pongas números de posición.** Para puntuación, proposiciones, sintaxis, adjetivos y adverbios se marca la respuesta dentro de la oración, como se explica abajo.

## Campos comunes

```json
{
  "tema": "coma",
  "fuente": "11, ejercicio III.2",
  "formato": "puntuacion",
  "enunciado": "Coloque las comas que faltan en la siguiente oración.",
  "explicacion": "Solo si el solucionario la trae; si no, omite el campo."
}
```

- `tema`: uno de los identificadores de la tabla del final.
- `fuente`: número del solucionario y número del ejercicio o inciso.
- `formato`: uno de los nueve de abajo.
- `enunciado`: la consigna tal cual.

## Formatos

### 1. `texto`: respuesta corta escrita

```json
{
  "formato": "texto",
  "texto": "El arbol del patio dio frutos.",
  "respuestas": [
    {"pregunta": "Palabra corregida", "correcta": "árbol", "tambien_valen": []}
  ]
}
```

`texto` es el contexto que ve el alumno, sin la respuesta. Una entrada en `respuestas` por cada cosa que se pide. Si el solucionario da alternativas (`a/b`), la primera va en `correcta` y las demás en `tambien_valen`.

### 2. `normativa`: localizar el error y corregirlo

```json
{
  "formato": "normativa",
  "casos": [
    {"oracion": "Las viajeras estaban medias cansadas.", "error": "medias cansadas", "correccion": "medio cansadas"},
    {"oracion": "El informe quedó listo a tiempo.", "error": "CORRECTA", "correccion": "CORRECTA"}
  ]
}
```

`error` es el fragmento tachado, copiado literal. `correccion` es lo que el solucionario pone en su lugar.

### 3. `eleccion`: elegir entre opciones

```json
{
  "formato": "eleccion",
  "texto": "Espero que ___ tiempo para estudiar.",
  "opciones": ["haya", "halla", "aya"],
  "correcta": "haya"
}
```

`correcta` tiene que ser una de las `opciones`.

### 4. `conjunciones`: completar espacios

```json
{
  "formato": "conjunciones",
  "texto": "Tiene prisa, ___ esperará en la fila ___ le toque.",
  "respuestas": ["pero", "hasta que"]
}
```

Cada espacio se escribe `___`. Una respuesta por espacio, en orden.

### 5. `puntuacion`: colocar signos

```json
{
  "formato": "puntuacion",
  "marcado": "Si llueve mañana [,] iremos al cine [;] si no [,] al parque."
}
```

Escribe la oración completa y pon **entre corchetes, separado por espacios**, cada signo que el alumno debe colocar. El punto final va pegado a la última palabra y sin corchetes. Un signo opcional se marca con `?`: `[,?]`. Los signos que ya trae el enunciado se dejan sin corchetes.

### 6. `proposiciones`: encerrar proposiciones entre paréntesis

```json
{
  "formato": "proposiciones",
  "marcado": "(Cuando llegó el profesor) (todos se callaron)."
}
```

La oración con los paréntesis donde los pone el solucionario.

### 7. `sintaxis`: siglas y límite sujeto-predicado

```json
{
  "formato": "sintaxis",
  "marcado": "La[MD] profesora[N] |S/P| corrigió[N] los exámenes ayer."
}
```

- Pega cada sigla, entre corchetes, a **la palabra sobre la que está escrita en el solucionario**: `profesora[N]`. No decidas tú dónde va: cópiala donde la pone el solucionario.
- Las palabras sin sigla van sin nada.
- Si en el Word no queda claro a qué palabra corresponde una sigla, marca el ejercicio con `"dudoso": true`.
- El límite entre sujeto y predicado se marca entre dos palabras con `|S/P|`. Si el predicado va primero, `|P/S|`. Si el predicado se retoma después del sujeto, agrega un segundo `|S/P|`.
- Sujeto tácito: no marques límite en la oración y agrega `"limite": "ST/P"`. Oración unimembre: `"limite": "OU – P"`.
- Siglas válidas: N, MD, MI, MD (Ap.), MI (c.c.), OD, OI, C, PS, PO, A, MP, M.Imp.

### 8. `adjetivos` y `adverbios`: qué palabra modifica

```json
{
  "formato": "adjetivos",
  "marcado": "La casa grande[→casa] y antigua[→casa] tenía un jardín hermoso[→jardín]."
}
```

Pega a cada adjetivo o adverbio la palabra que modifica: `[→palabra]`. Si esa palabra aparece más de una vez en la oración, indica cuál con `#`: `[→casa#2]` es la segunda «casa».

### 9. `redaccion`: escribir un texto

```json
{
  "formato": "redaccion",
  "consigna": "Redacte un correo formal a su docente para solicitar una prórroga.",
  "requisitos": ["Saludo formal", "Motivo de la solicitud", "Despedida"],
  "respuesta_modelo": "Solo si el solucionario la trae."
}
```

## Temas

| Solucionario | `tema` | Formatos posibles |
|---|---|---|
| 1. Introducción a la estructura textual | `estructura` | texto, normativa, redaccion |
| 2. Acentuación | `acentuacion` | texto, normativa |
| 3. Sustantivo | `sustantivo` | texto, normativa, redaccion |
| 4. Adjetivo | `adjetivo` | adjetivos, texto, normativa, redaccion |
| 5. Artículo | `articulo` | texto, normativa, redaccion |
| 6. Adverbio | `adverbio` | adverbios, texto, normativa, redaccion |
| 7. Pronombres | `pronombres` | texto, normativa, redaccion |
| 8. Verbo | `verbo` | texto, normativa |
| 9. Verboides | `verboides` | texto, normativa, redaccion |
| 10. Nexos | `nexos` | conjunciones, texto, normativa, redaccion |
| 11. Puntuación I: coma | `coma` | puntuacion, redaccion |
| 12. Puntuación II: punto y coma, dos puntos | `punto-y-coma` | puntuacion, redaccion |
| 13. Oración, proposición, locución | `oracion` | proposiciones, texto |
| 14. Sujeto | `sujeto` | sintaxis, texto |
| 15. Predicado I (OD y OI) | `objetos` | sintaxis, normativa, texto |
| 16. Predicado II (C) | `circunstancial` | sintaxis, texto |
| 17. Predicado III (PS y PO) | `predicativos` | sintaxis, texto |
| 18. Voz pasiva | `voz-pasiva` | sintaxis, normativa, texto, redaccion |
| 19. Ortografía I y 20. Ortografía II | `letras` | texto, normativa, eleccion |
| 21. Correos electrónicos formales | `correo` | normativa, redaccion |
| 23. Ejercicios de repaso | `repaso` | texto, normativa, redaccion, eleccion |

Si un ejercicio no encaja en ninguno de los formatos de su tema, inclúyelo con el formato más parecido y `"dudoso": true`.

## Entrega

Un archivo JSON por solucionario, con el número como nombre: `11.json`, `14.json`, etc. Esos archivos van en `Solucionarios/_quiz/` y **no se suben al repositorio** (es público).
