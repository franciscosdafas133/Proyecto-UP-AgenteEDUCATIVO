# TASK-54 — Definir la ficha del pedido (propuesta)

**Depende de:** nada  
**Entrada:** `../pedagogia.py`, `../revision.py`, `../intencion.py`, `../responder_pluma.py`, cascada del PR #34  
**Salida:** `../extraido/comprension/ficha.md`

## Objetivo

Escribir qué entrega el paso 1 en cada mensaje del alumno, para que la búsqueda, la revisión, la RAE y el quiz lean lo mismo en vez de tener cada uno su regla.

## Qué hacer

1. Campos de la ficha: `quiere` (una intención), `sigue_tema` (sí/no), `sobre` (palabra, tema o texto), `buscar` (qué buscar en el manual), `espera` (definición, pista, solución, corrección, actividad).
2. Una sola lista de intenciones que junte las de la cascada (revision, texto, ejercicio, concepto, intento, ayuda, temas, social, otro) con rae, quiz, foto y guiada.
3. Para cada regla de hoy, anotar qué campo de la ficha la reemplaza.

## Termina cuando

El usuario aprueba la ficha.

## Prohibido

Agregar campos que ningún paso vaya a leer.
