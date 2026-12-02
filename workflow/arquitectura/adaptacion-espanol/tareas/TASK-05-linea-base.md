# TASK-05 — Línea base antes de tocar nada

**Depende de:** TASK-04  
**Carpeta:** `../hipporag/`  
**No tocar:** `../../codigo/hipporag/`

## Objetivo

Dejar una red de seguridad: la copia editable parte igual que el original, y hay una prueba que falla si alguien mueve el método.

## Qué hacer

1. Diff de `../hipporag/src` contra `../../codigo/hipporag/src`. Antes de cualquier traducción, el código fuente coincide (salvo `ORIGEN.md`).
2. Escribir `../invariantes.py` que, sobre esta copia, exija y falle si desaparece:
   - claves `named_entities`, `triples`, huecos `${passage}`, `{passage}`, `{named_entity_json}`
   - marcadores `[[ ## question ## ]]`, `[[ ## fact_before_filter ## ]]`, `[[ ## fact_after_filter ## ]]`, `[[ ## completed ## ]]`
   - claves `query_to_fact` y `query_to_passage`
   - molde `Instruct:` / `Query:` en `NVEmbedV2.py`
   - `directed=False` en `run_ppr`
   - `text_processing('Ñandú en Bogotá') == 'ñandú en bogotá'`
   - `qa_top_k` por defecto 5 y `retrieval_top_k` 200 (no reescribir esos números)
3. Correr el script en verde y guardar la salida.

## Termina cuando

`../invariantes.py` sale 0 sobre la copia todavía en inglés, y el diff de `src/` contra el original no muestra cambios de método.

## Prohibido

Traducir plantillas en esta tarea. Cambiar AD-1 o AD-3.
