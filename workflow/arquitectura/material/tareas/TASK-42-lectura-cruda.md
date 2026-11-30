# TASK-42 — Lectura de los pasajes

**Depende de:** TASK-41  
**Entrada:** `../extraido/lectura/mensajes.json`  
**Salida:** `../extraido/lectura/lectura-cruda.json`

## Objetivo

Pedir al modelo que lea los pasajes y razone, con la plantilla ya armada. Se guarda la respuesta cruda, sin cortarla.

## Qué hacer

1. Enviar cada mensaje a `gemini-3.5-flash`.
2. Guardar el texto completo que devuelve, uno por pregunta.
3. No reescribir ni resumir esa salida.

## Termina cuando

`comprobar_lectura_cruda.py` sale 0.

## Prohibido

Cambiar los pasajes del mensaje. Pedir una respuesta que no salga de esos pasajes.
