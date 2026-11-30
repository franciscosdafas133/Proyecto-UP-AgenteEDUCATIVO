# TASK-02 — Reconocimiento del flujo (copia local)

Fecha: 2026-11-13  
Copia: `hipporag/`  
Commit verificado en `hipporag/COMMIT`: `d5c8329422e0a0b834a15874545cb6a74b4f9b26` (corto `d5c8329`)  
Contraste: `../../flujo-de-trabajo-ingles/hipporag2-flujo.png`

## Entradas del método

| Entrada | Archivo | Línea | Función |
|---|---|---|---|
| Indexar corpus | `src/hipporag/HippoRAG.py` | 499 | `index` |
| Preguntar y responder | `src/hipporag/HippoRAG.py` | 892 | `rag_qa` |

Camino por defecto: `openie_mode = online`. Si es `offline`, `index` llama `pre_openie` (línea 528–529) y no es este recorrido.

---

## A. Indexación (`index`)

Orden observado en el código local:

| # | Paso | Función / sitio | Línea | Nota |
|---|---|---|---|---|
| 1 | Documentos | `index` | 499 | Lista de `str` o `Chunk` |
| 2 | Un chunk | `_preprocess_docs` | 429 → usada en 525 | Un documento = un chunk |
| 3 | Embedding del pasaje + traza | `chunk_embedding_store.insert_strings` + `chunk_metadata` | 531–541 | Hash del contenido; `source_id` en metadata |
| — | ¿OpenIE ya guardado? | `load_existing_openie` | 544–545 / def 1354 | Si el chunk ya tiene OpenIE, no entra al LLM |
| 4 | NER | `openie.batch_openie` → `OpenIE.ner` | HippoRAG 549; openie_openai 91, 186 | Lote: primero todos los NER |
| 5 | Triples | `OpenIE.triple_extraction` | openie_openai 132, y el segundo lote en `batch_openie` | Segundo lote, con entidades del NER |
| 6 | Guardar OpenIE | `merge_openie_results`, `_save_openie_state` | 550–553 | Atado al id del chunk |
| 7 | Normalizar | `text_processing` sobre triples | 563 | No sobre el texto del pasaje |
| 8 | Embeddings entidad y hecho | `entity_embedding_store` / `fact_embedding_store` | 568–572 | |
| 9 | Aristas de hecho | `add_fact_edges` | 582 / def 1179 | |
| 10 | Aristas de pasaje | `add_passage_edges` | 583 / def 1230 | Devuelve `num_new_chunks` |
| — | ¿Chunk nuevo? | `if num_new_chunks > 0` | 585 | |
| 11 | Sinonimia | `add_synonymy_edges` | 588 / def 1278 | Solo si hubo chunk nuevo |
| 12 | Guardar grafo | `augment_graph`, `save_igraph` | 590–591 | Si no hay chunk nuevo, no reescribe el pickle |

### Desvíos de indexación

| Condición | Efecto | Código |
|---|---|---|
| Chunk ya tenía OpenIE | Salta NER y triples; sigue a normalizar con lo guardado | 544–550: `batch_openie` solo si `len(chunk_keys_to_process) > 0` |
| NER o triples fallan | `RuntimeError`; index se detiene | openie_openai `batch_openie` tras los lotes |
| Conteos chunk/NER/triples no coinciden | `StateConsistencyError` | 557–558 |
| `num_new_chunks == 0` | No sinonimia, no `augment_graph`, no `save_igraph` | 585–591 |

---

## B. Consulta (`rag_qa` → `retrieve` → `qa`)

| # | Paso | Función | Línea | Nota |
|---|---|---|---|---|
| 13 | Entrada | `rag_qa` | 892 | Si la entrada ya es `QuerySolution`, salta retrieve (934–938) |
| 14 | Cargar índice | `prepare_retrieval_objects` | 747–748 / def 1750 | Una vez si `not ready_to_retrieve` |
| 15 | Dos embeddings de la pregunta | `get_query_embeddings` | 750 / def 1818 | Antes del `for` de queries |
| — | Bucle | `for query in queries` | 754 | Vuelta de “otra pregunta” |
| 16 | Puntaje de hechos | `get_fact_scores` | 756 / def 1892 | |
| 17 | Cinco candidatos | `rerank_facts` | 757 / def 2124 | Incluye el filtro LLM |
| 18 | Filtro | `DSPyFilter` vía `rerank_facts` → `rerank_filter` | `rerank.py` | |
| 19 | Emparejar | `difflib.get_close_matches` | `rerank.py` 118 | cutoff 0.0 |
| — | ¿Quedó hecho? | `len(top_k_facts) == 0` | 762 | |
| 20–22 | Grafo | `graph_search_with_fact_entities` → `run_ppr` | 766–771 / 2008 / 2177 | Pesos frases, pasajes × 0,05, PPR |
| 20b | Solo embeddings | `dense_passage_retrieval` | 764 / def 1930 | Sin PPR |
| 23 | Corte 200 | `_build_retrieval_result` | 773 / def 796 | `retrieval_top_k` |
| 24 | Cinco para leer | `qa` corta `docs[:qa_top_k]` | 1141 | |
| 25 | Lectura | `qa` arma prompt + plantilla | 1143–1158 | |
| 26 | Respuesta | `split('Answer:')` | 1169 | |

### Desvíos de consulta

| Condición | Efecto | Código |
|---|---|---|
| Filtro deja 0 hechos | DPR, sin PageRank; luego mismo corte | 762–764 |
| Otra pregunta del lote | Vuelve al cuerpo del `for` (paso 16), no a get_query_embeddings | 754 |
| Suma de pesos PPR ≤ 0 | `StateConsistencyError` | dentro de `graph_search_with_fact_entities` |
| `max_qa_steps > 1` / IRCoT | No es `rag_qa`; es `retrieve_ircot` (804) | Fuera del camino por defecto |

---

## Contraste con `hipporag2-flujo.png`

| Gráfico | Código local | ¿Cuadra? |
|---|---|---|
| Pasaje se embebe antes del LLM | `insert_strings` en 531, OpenIE en 544+ | Sí |
| NER y triples en lotes, no bucle por pasaje uno a uno | `batch_openie` | Sí (el gráfico lo describe como lote) |
| Salto si OpenIE guardado | 544–550 | Sí |
| Sin sinonimia / save si no hay chunk nuevo | 585–591 | Sí |
| Filtro vacío → DPR → corte | 762–773 | Sí |
| Etiquetas QA en `HippoRAG.py` | 1145–1146, 1169 | Sí |
| IRCoT no es el camino de `rag_qa` | `retrieve_ircot` aparte; defecto 1 paso | Sí |

**Desajuste menor anotado:** el gráfico numera “¿Queda otro pasaje?” como vuelta lógica; la implementación real hace un lote de NER y luego un lote de triples. El resultado es el mismo conjunto de extracciones; no es un `for` pasaje→NER→triples→siguiente.

---

## Cierre TASK-02

Mapa del camino `index` → `rag_qa` con desvíos, escrito abriendo la copia local y contrastado con el flujo en inglés. Condición de terminación cumplida.
