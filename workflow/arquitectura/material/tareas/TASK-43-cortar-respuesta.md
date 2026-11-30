# TASK-43 — Cortar en Respuesta:

**Depende de:** TASK-42  
**Entrada:** `../extraido/lectura/lectura-cruda.json`  
**Salida:** `../extraido/lectura/respuestas.json`

## Objetivo

Quedarse con la respuesta corta, igual que `HippoRAG.qa`: parte el texto en `Respuesta:`.

## Qué hacer

1. Si el texto crudo contiene `Respuesta:`, la respuesta es lo que va después, sin espacios de más.
2. Si no contiene esa etiqueta, la respuesta es el texto crudo entero.
3. No completar ni corregir la frase.

## Termina cuando

`comprobar_respuesta.py` sale 0.

## Prohibido

Buscar `Answer:`. Inventar una respuesta si el corte falla.
