# TASK-19 — Grafo de hechos

> Bloqueada. El paper no termina el grafo sin embeddings ni sinonimia. Esos pasos son TASK-27 → TASK-31.

**Depende de:** TASK-18  
**Salida:** `../extraido/grafo-hechos.json`

## Objetivo

Armar el grafo que sale de OpenIE: nodos de pasaje, nodos de frase y aristas de relación y de contexto.

## Qué hacer

1. Un nodo `passage` por pasaje, con `source_id`.
2. Un nodo `entity` por sujeto u objeto.
3. Una arista `relation` por triple, guardando también el predicado y el `passage_id`.
4. Una arista `context` entre el pasaje y cada frase que aparece en sus triples.
5. Marcar `incluye_sinonimia: false` e `incluye_embeddings: false`.

## Termina cuando

`comprobar_grafo.py` sale 0.

## Prohibido

Aristas de sinonimia, vectores, PageRank y filtro de la pregunta.
