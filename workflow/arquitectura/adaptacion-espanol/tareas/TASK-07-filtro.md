# TASK-07 — Filtro en español sin tocar el parser

**Depende de:** TASK-06  
**Carpeta:** `../hipporag/`

## Objetivo

Pasar al español la orden y los 10 ejemplos. El código que parte la respuesta no se edita.

## Cómo

1. Crear un JSON en español (junto a `prompts/`, por ejemplo `prompts/filter_es.json`) copiando la estructura de `filter_default_prompt.py`.
2. Traducir la orden: como máximo 4 hechos de la lista, no inventar, lista vacía si ninguno sirve.
3. Traducir cada ejemplo entero: pregunta, hechos de entrada y hechos que deja.
4. Apuntar `rerank_dspy_file_path` a ese JSON. No reescribir `rerank.py`.

## Qué no cambia

- `[[ ## question ## ]]`, `[[ ## fact_before_filter ## ]]`, `[[ ## fact_after_filter ## ]]`, `[[ ## completed ## ]]`
- Clave JSON `fact` y la forma de tres strings
- Tope 512
- `difflib` (cutoff 0.0)
- El límite de 4

## Termina cuando

`rerank.py` es idéntico al original. `invariantes.py` en verde. El JSON en español conserva los marcadores y la clave `fact`.
