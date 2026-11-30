# TASK-44 — Comparar la respuesta corta con la cita

**Depende de:** TASK-43  
**Entrada:** `../extraido/lectura/respuestas.json`, `../extraido/lectura/preguntas.jsonl`  
**Salida:** `../informe-lectura-qa.md`

## Objetivo

Ver si la respuesta corta contiene la cita leída del material.

## Qué hacer

1. En una pregunta con soporte, hay acierto si la cita aparece en la respuesta corta, sin distinguir mayúsculas.
2. Las preguntas sin soporte no entran en la cuenta. Se copia lo que dijo el modelo y se marca que el curso no las trata.
3. Escribir la cuenta `aciertos` con el mismo número que sale de esa regla.

## Termina cuando

`comprobar_informe_lectura_qa.py` sale 0.

## Prohibido

Contar como acierto una paráfrasis que no trae la cita. Presentar la mitosis o la fórmula del agua como contenido del curso.
