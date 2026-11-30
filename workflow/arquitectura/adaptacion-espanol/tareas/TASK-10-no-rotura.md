# TASK-10 — Comprobar que el método no se rompió

**Depende de:** TASK-09  
**Contrasta:** `../hipporag/` contra `../../codigo/hipporag/`

## Objetivo

Cerrar el lote AD-2: el recuperador sigue el mismo flujo; solo cambió el idioma de los textos permitidos.

## Diff permitido

| Puede diferir | No puede diferir |
|---|---|
| `prompts/templates/ner.py` | `run_ppr` (`directed=False`, damping) |
| `prompts/templates/triple_extraction.py` | `add_fact_edges`, `add_passage_edges`, `add_synonymy_edges` |
| `prompts/linking.py` (solo las dos frases) | `text_processing` |
| JSON nuevo del filtro + la ruta `rerank_dspy_file_path` | `rerank.py` (parser y difflib) |
| plantilla nueva `rag_qa_<dataset>.py` | `qa_top_k`, `retrieval_top_k`, `linking_top_k`, `passage_node_weight` |
| líneas de etiquetas y `split` en `HippoRAG.py` | `NVEmbedV2.py` (molde Instruct/Query) |
| | `openie_openai.py` |

`rag_qa_musique.py` del original se conserva en la copia.

## Qué hacer

1. `diff -rq` de `src/` y listar archivos distintos. Si aparece uno fuera de la tabla, revertir ese archivo desde `../../codigo/hipporag/`.
2. Correr `../invariantes.py` en verde.
3. Escribir `../no-rotura.md`: archivos tocados, invariantes OK, y la frase “AD-1 y AD-3 no se aplicaron”.

## Termina cuando

`no-rotura.md` existe y el diff no muestra cambios de grafo, PageRank, cortes ni parser.
