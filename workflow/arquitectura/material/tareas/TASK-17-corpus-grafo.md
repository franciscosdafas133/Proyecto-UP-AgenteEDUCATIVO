# TASK-17 — Congelar el corpus del grafo

**Depende de:** TASK-16  
**Entrada:** `../extraido/pasajes.jsonl`  
**Salida:** `../extraido/corpus-grafo.jsonl`

## Objetivo

Fijar la lista de pasajes que va a entrar al grafo, con título, texto y `source_id`.

## Qué hacer

1. Copiar cada pasaje a `corpus-grafo.jsonl` sin reescribir el texto.
2. Conservar `id`, `title`, `text`, `page` y `source_id`.
3. No agregar vectores ni llamar al LLM.

## Termina cuando

`comprobar_corpus_grafo.py` sale 0.

## Prohibido

Embeddings, OpenIE, PageRank.
