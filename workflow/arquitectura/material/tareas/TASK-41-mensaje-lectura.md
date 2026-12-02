# TASK-41 — Mensaje de lectura con los cinco pasajes

**Depende de:** TASK-40  
**Entrada:** `../extraido/lectura/preguntas.jsonl`, `../extraido/lectura/ppr.json`, `../extraido/corpus-grafo.jsonl`, plantilla `rag_qa_curso.py`  
**Salida:** `../extraido/lectura/mensajes.json`

## Objetivo

Armar, para cada pregunta, el mensaje que `HippoRAG.qa` manda a leer. Todavía no se llama al modelo.

## Qué hacer

1. Tomar las preguntas de `extraido/lectura/preguntas.jsonl` y los cinco primeros pasajes de `extraido/lectura/ppr.json`, en ese orden.
2. Por cada pasaje escribir `Título: {título}` y, debajo, el texto del pasaje.
3. Cerrar el mensaje de usuario con `Pregunta: {pregunta}` y `Pensamiento:`.
4. Anteponer el sistema y el ejemplo de `rag_qa_curso.py`, sin cambiarlos.

## Termina cuando

`comprobar_mensaje_lectura.py` sale 0.

## Prohibido

Llamar al LLM. Mandar más de cinco pasajes. Usar pasajes que no estén en ese ranking.
