# TASK-03 — Partes significativas del código (inventario local)

Fecha: 2026-11-13  
Copia: `hipporag/src/hipporag/`  
Commit: `d5c8329`  
Verificado abriendo los archivos listados.

## En el camino por defecto (`index` + `rag_qa`)

| Paso | Parte | Archivo | Función | ¿Texto en inglés? |
|---|---|---|---|---|
| 1 | Documentos | `HippoRAG.py` | `index` (499) | No |
| 2 | Un chunk | `HippoRAG.py` / preprocessing | `_preprocess_docs` (429) | No |
| 3 | Hash, embedding pasaje, metadata | `HippoRAG.py` | `index` 531–541 | No (traza) |
| 4 | NER | `prompts/templates/ner.py` + `information_extraction/openie_openai.py` | `OpenIE.ner` (91); lote en `batch_openie` (186) | **Sí** — instrucción y ejemplo Radio City |
| 5 | Triples | `prompts/templates/triple_extraction.py` + `openie_openai.py` | `triple_extraction` (132) | **Sí** — instrucción RDF y ejemplo (importa párrafo de `ner.py` línea 1) |
| 6 | Guardar OpenIE | `HippoRAG.py` | `merge_openie_results`, `_save_openie_state` | No (traza) |
| 7 | Normalizar | `utils/misc_utils.py` | `text_processing` (91) | No — `isalnum()` Unicode; prueba local: `Ñandú en Bogotá` → `ñandú en bogotá` |
| 8 | Embeddings entidad/hecho | `HippoRAG.py` | `insert_strings` 568–572 | No prompt |
| 9 | Aristas de hecho | `HippoRAG.py` | `add_fact_edges` (1179) | No |
| 10 | Aristas de pasaje | `HippoRAG.py` | `add_passage_edges` (1230) | No (`edge_kind = passage`) |
| 11 | Sinonimia | `HippoRAG.py` | `add_synonymy_edges` (1278) | No (KNN) |
| 12 | Guardar grafo | `HippoRAG.py` | `augment_graph`, `save_igraph` | No |
| 13 | Entrada consulta | `HippoRAG.py` | `rag_qa` (892) | No |
| 14 | Cargar índice | `HippoRAG.py` | `prepare_retrieval_objects` (1750) | No |
| 15 | Embeddings de la pregunta | `prompts/linking.py` + `embedding_model/NVEmbedV2.py` | `get_query_embeddings` (1818); `get_query_instruction` | **Sí** — `query_to_fact` y `query_to_passage`; molde `Instruct:`/`Query:` en NVEmbedV2.py:78 |
| 16 | Puntaje hechos | `HippoRAG.py` | `get_fact_scores` (1892) | No |
| 17 | Cinco candidatos | `HippoRAG.py` | `rerank_facts` (2124) | No (elige top-k) |
| 18 | Filtro | `prompts/filter_default_prompt.py` + `rerank.py` | `DSPyFilter.rerank` | **Sí** — system + 10 demos; marcadores `[[ ## ... ## ]]` en rerank.py:32–33 |
| 19 | Emparejar | `rerank.py` | `difflib.get_close_matches` (118) | No |
| 20 | Peso frases | `HippoRAG.py` | `graph_search_with_fact_entities` (2008) | No |
| 21 | Peso pasajes | `HippoRAG.py` | dentro de graph_search + `dense_passage_retrieval` (1930) | No |
| 22 | PageRank | `HippoRAG.py` | `run_ppr` (2177); `directed=False` en 2208 | No |
| 23 | Corte 200 | `HippoRAG.py` | `_build_retrieval_result` (796) | No (traza) |
| 24 | Corte 5 lectura | `HippoRAG.py` | `qa` 1141 | No |
| 25 | Lectura | `prompts/templates/rag_qa_musique.py` + `HippoRAG.py` 1145–1146 | `qa` (1117) | **Sí** — sistema, ejemplo; etiquetas `Wikipedia Title:`, `Question:`, `Thought:` |
| 26 | Respuesta | `HippoRAG.py` | `split('Answer:')` (1169) | Depende de la etiqueta del 25; no es prompt |

## Quién llama a cada plantilla con inglés

| Plantilla | Quién |
|---|---|
| `ner.py` | `openie_openai.OpenIE.ner` |
| `triple_extraction.py` | `openie_openai.OpenIE.triple_extraction` |
| `linking.py` | `HippoRAG.get_query_embeddings` / `get_fact_scores` / `dense_passage_retrieval` |
| `filter_default_prompt.py` | `rerank.DSPyFilter` si `rerank_dspy_file_path` es null |
| `rag_qa_musique.py` | `HippoRAG.qa` si no hay `rag_qa_<dataset>` |

## Fuera del camino por defecto (existen, no tocar para el idioma de `rag_qa`)

| Archivo | Motivo |
|---|---|
| `prompts/templates/ner_query.py` | Ningún import en `src/` que lo use en este commit |
| `prompts/templates/ircot_*.py` | Solo IRCoT / `retrieve_ircot` |
| `prompts/dspy_prompts/filter_llama3.3-70B-Instruct.json` | No carga si la ruta DSPy es null |
| `StandardRAG.py` | Otro recuperador |
| `openie_vllm_offline.py`, `openie_transformers_offline.py` | Modo offline |

## Claves / marcadores que el código busca por nombre

| Cadena | Dónde |
|---|---|
| `named_entities` | `openie_openai.py` 68, 140 |
| `triples` | parser de triples en openie |
| `${passage}`, `{passage}`, `{named_entity_json}` | plantillas NER/triples |
| `[[ ## question ## ]]`, `fact_before_filter`, `fact_after_filter`, `completed` | `rerank.py` 32–33 |
| `query_to_fact`, `query_to_passage` | `linking.py` + llamadas en HippoRAG |
| `Answer:` | `HippoRAG.py` 1169 |

## Cierre TASK-03

Inventario con archivo, función y marca de inglés/sin idioma, verificado en la copia local. Condición de terminación cumplida.
