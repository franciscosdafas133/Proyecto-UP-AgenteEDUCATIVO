# TASK-04 — Contraste con cambios-de-adaptacion

Fecha: 2026-11-13  
Documento: `../cambios-de-adaptacion.md`  
Código: `hipporag/src/hipporag/` @ `d5c8329`  
Apoyo: `partes-idioma.md`, `../../flujo-de-trabajo-espanol/adaptacion-detalle.md`

## Tabla de contraste

| Cambio (AD / paso) | Archivo en hipporag/ | Función / sitio | ¿Cuadra con cambios-de-adaptacion? | Nota |
|---|---|---|---|---|
| AD-2 · paso 4 NER | `prompts/templates/ner.py` | `OpenIE.ner` | **Cuadra** | Existe. Instrucción EN + Radio City. Clave `named_entities` y `${passage}` presentes. |
| AD-2 · paso 5 Triples | `prompts/templates/triple_extraction.py` | `OpenIE.triple_extraction` | **Cuadra** | Existe. Línea 1 importa `one_shot_ner_paragraph` y `one_shot_ner_output` de `ner.py` → se cambian juntos. |
| AD-2 · paso 15 Embeddings pregunta | `prompts/linking.py` | `get_query_instruction`; usado en `get_query_embeddings` | **Cuadra** | `query_to_fact` y `query_to_passage` en inglés. Claves con esos nombres. |
| AD-2 · paso 15 molde | `embedding_model/NVEmbedV2.py:78` | prefijo Instruct/Query | **Cuadra** | Molde a dejar; frase de dentro = linking.py. |
| AD-2 · paso 18 Filtro | `prompts/filter_default_prompt.py` + `rerank.py` | `DSPyFilter` | **Cuadra** | Default usa `best_dspy_prompt` si path null. Marcadores `[[ ## ... ## ]]` en rerank.py:32–33. Clave `fact` en el esquema. |
| AD-2 · paso 25 Lectura plantilla | `prompts/templates/rag_qa_musique.py` | `qa` render | **Cuadra** | Sistema y ejemplo EN. |
| AD-2 · paso 25–26 Etiquetas | `HippoRAG.py` 1145–1146, 1169 | `qa` | **Cuadra** | `Wikipedia Title:`, `Question:`, `Thought:` escritos aquí; `split('Answer:')` aquí. El MD lo dice bien: mismas palabras en plantilla y split. |
| AD-1 · embeddings | config `embedding_model_name` + stores en `index`/`get_query_embeddings` | — | **Cuadra** | No es un prompt. El MD lo pone fuera de la tabla de 5 reescrituras; correcto. |
| AD-3 · umbral 0,8 | `add_synonymy_edges` + config | — | **Cuadra** | Solo si cambia el modelo. Sin prompt. |
| Normalización (no tocar) | `utils/misc_utils.py` `text_processing` | — | **Cuadra** | Conserva ñ/tildes (`ñandú en bogotá`). |
| No traducir grafo/PPR/difflib | `add_*_edges`, `run_ppr`, `rerank.py:118` | — | **Cuadra** | Sin instrucción de idioma. |
| LLM buen español | configuración LLM | — | **Cuadra** (requisito, no archivo de prompt) | Pedido por REQ-05; no es fila de la tabla de 5. |

## Huecos / matices (no bloquean el contraste)

| Tema | Detalle |
|---|---|
| “Cinco partes” vs sexta línea de código | El MD agrupa las etiquetas dentro del paso 25. En código son dos sitios (`rag_qa_musique.py` + `HippoRAG.py`). El contenido del MD es correcto; no falta un cambio oculto. |
| `ner_to_node` / `query_to_node` / `query_to_sentence` | En `linking.py` y no las usa este camino. El MD de adaptación no pide traducirlas. Correcto. |
| JSON `filter_llama3.3-70B-Instruct.json` | Existe; el camino default no lo carga. Adaptación vía `rerank_dspy_file_path` como dice antecedentes. |

## Veredicto

Todas las filas de `cambios-de-adaptacion.md` apuntan a archivos y funciones reales en esta copia. **No hay hueco que invalide el documento.** No se editaron plantillas en esta tarea.

## Cierre TASK-04

Tabla de contraste con veredicto cuadra por cada cambio. Condición de terminación cumplida.
