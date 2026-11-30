# TASK-10 — Diff de no-rotura

Fecha: 2026-11-13  
Comparado: `adaptacion-espanol/hipporag/src` vs `codigo/hipporag/src`  
Invariantes: OK

## Archivos que diferencian (permitidos)

| Archivo | Motivo (AD-2) |
|---|---|
| `prompts/templates/ner.py` | Instrucción y ejemplo en español |
| `prompts/templates/triple_extraction.py` | Instrucción y ejemplo en español (mismo párrafo que NER) |
| `prompts/linking.py` | Frases `query_to_fact` y `query_to_passage` en español |
| `prompts/filter_es.json` | **Nuevo.** Filtro en español (10 demos) |
| `prompts/templates/rag_qa_curso.py` | **Nuevo.** Lectura en español |
| `HippoRAG.py` | Solo etiquetas `Título:` / `Pregunta:` / `Pensamiento:` y `split('Respuesta:')` |
| `utils/config_utils.py` | `rerank_dspy_file_path` → `filter_es.json`; `dataset` por defecto `curso` |

`rag_qa_musique.py` del original **se conserva** en la copia.

## Archivos idénticos al original (método intacto)

- `information_extraction/openie_openai.py` (parser)
- `rerank.py` (marcadores y difflib)
- `embedding_model/NVEmbedV2.py` (molde `Instruct:` / `Query:`)
- `utils/misc_utils.py` (`text_processing`)
- Funciones de grafo / PPR / pesos en `HippoRAG.py` (mismas firmas; `directed=False` sigue)

## AD-1 y AD-3

**No se aplicaron.** El modelo de embeddings y el umbral de sinonimia 0,8 quedan como en el original. Este lote es solo el texto (AD-2).

## Conclusión

El recuperador en `adaptacion-espanol/hipporag/` habla en español en NER, triples, filtro, instrucciones de consulta y lectura. El algoritmo del paper no se reescribió.
