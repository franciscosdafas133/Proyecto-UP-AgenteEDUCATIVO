# TASK-03 — Reconocer cada parte significativa del código

**Estado:** hecha (entregable `../partes-idioma.md`)  
**Depende de:** TASK-02  
**Enlace:** REQ-05  
**Carpeta de trabajo:** `../hipporag/src/hipporag/`

## Objetivo

Inventariar cada parte del proceso (no cada línea): archivo, función, qué hace, y si lleva texto en inglés.

## Archivos a abrir (locales)

- `HippoRAG.py`
- `information_extraction/openie_openai.py`
- `prompts/templates/ner.py`, `triple_extraction.py`, `rag_qa_musique.py`
- `prompts/linking.py`, `prompts/filter_default_prompt.py`
- `rerank.py`
- `utils/misc_utils.py` (`text_processing`)
- `embedding_model/NVEmbedV2.py`
- Apoyo: `../partes-idioma.md`

## Qué hacer

1. Recorrer el inventario del camino: preproceso, NER, triples, normalización, embeddings, aristas, sinonimia, puntaje de hechos, filtro, difflib, pesos, PageRank, cortes, QA y split.
2. Por cada parte: ruta real bajo `../hipporag/`, nombre de función, número de paso del flujo.
3. Marcar: tiene texto en inglés / no tiene idioma.
4. Separar lo que no corre por defecto: `ner_query.py`, IRCoT, `StandardRAG`, OpenIE offline.

## Termina cuando

Cada parte importante del flujo tiene archivo y función apuntados en esta copia local, y está dicho si lleva inglés o no.

## Entregable

Actualizar o confirmar `../partes-idioma.md` con rutas verificadas abriendo los archivos.
