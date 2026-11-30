# TASK-18 — OpenIE de todo el corpus

> Bloqueada. El corpus se parte en lotes (TASK-21 → TASK-25) y se une en TASK-26. Un solo lote fallido no debe gastar el resto.

**Depende de:** TASK-17  
**Modelo:** `gemini-3.5-flash`  
**Salida:** `../extraido/openie-corpus.json`

## Objetivo

Sacar entidades y triples de cada pasaje congelado, con el mismo tipo de llamada que la muestra.

## Qué hacer

1. Por cada pasaje: NER y luego triples.
2. Guardar `id`, `source_id`, `named_entities`, `triples` y `ok`.
3. Si un pasaje falla, dejar el error y seguir. Al menos el 90 % debe quedar en JSON válido.
4. Cada triple válido tiene tres strings.

## Termina cuando

`comprobar_openie_corpus.py` sale 0.

## Prohibido

Calcular embeddings. Armar aristas de sinonimia. Llamar a `index()`.
