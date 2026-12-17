# Material del curso

Fuente original (PDF) en `fuente/`. Aquí se preparan los pasajes que luego recibe HippoRAG con `index(docs)`.

## Estado

- Fuente: `fuente/material-nivelacion-2026-1.pdf` (Nivelación 2026-1, 168 páginas).
- Texto: `extraido/paginas.jsonl` (168 páginas del PDF).
- Pasajes: `extraido/corpus-grafo.jsonl` (194, de la página 5 a la 167).
- OpenIE de los 194: `extraido/openie-corpus.json`.
- Grafo de la indexación: `extraido/grafo-completo.json`. 1278 nodos y 15869 aristas (relación, contexto y sinonimia con umbral 0,8).
- Embeddings del corpus: `gemini-embedding-001` (768). Informe: `informe-indexacion.md`. El chat pregunta con `text-embedding-3-small` y no mezcla ese espacio: hasta reindexar, una pregunta de curso sigue el camino sin soporte.
- Recuperación: pendiente.

## Qué falta al armar el corpus

1. Extraer texto del PDF.
2. Segmentar en pasajes (HippoRAG no divide solo).
3. Poner título + cuerpo por pasaje (`title\ntext`).
4. Guardar la lista de pasajes (p. ej. JSON/JSONL) con `source_id` para trazabilidad.

## Reconstruir el grafo no es una ingesta completa

- **Reconstruir el grafo** (`python run_indexacion.py` o `--desde-cero`): rearma `grafo-umbral-095.json` desde los artefactos ya guardados (`corpus-grafo.jsonl`, `openie-corpus.json`, `embeddings.json`). No llama a la red, no vuelve a segmentar el PDF ni a calcular OpenIE o embeddings. `--desde-cero` solo agrega el manifiesto con los hashes de entrada y avisa si la segmentación actual ya no coincide con el corpus guardado.
- **Ingesta completa** (desde el PDF): `extraer_paginas.py` → `segmentar_pasajes.py` → `fijar_corpus.py` → OpenIE (`openie_lote.py`, `unir_openie.py`) → `calcular_embeddings.py` → `run_indexacion.py`. Si cambia la segmentación, corpus, OpenIE y embeddings se regeneran juntos. `calcular_embeddings.py` escribe también `extraido/embeddings-meta.json` (modelo, dimensión, hash de `embeddings.json` y huella del texto de cada pasaje); después hay que actualizar `manifiesto-indice.json` y subir el `embeddings.json` nuevo a otra carpeta del bucket.
- Al cargar el índice, `responder_pluma.py` valida con `indice_meta.py` que vectores, corpus, modelo y dimensión correspondan; si no, falla con un mensaje en vez de recuperar con vectores de otra edición. `python indice_meta.py` hace la misma comprobación a mano.
- El chat usa DPR (D1). El modo grafo (`PLUMA_CAMINO=grafo`) es experimental: `tareas/comprobar_paridad_grafo.py` exige que su ranking coincida con el de la evaluación (`motor_busqueda.py`) en casos representativos y sin red.

## Banco del quiz desde los solucionarios

`importar_solucionarios.py` crea en cada corrida una edición nueva en `Solucionarios/_quiz/_ediciones/<fecha>/` (fuera de git) con un archivo por tema, `manifiesto.json` (archivos, conteos y SHA-256) y `_reporte.md` (caída de cobertura respecto a la edición anterior y lista para revisión humana). Cada ejercicio se compara solo con el tramo del Word que indica `fuente`: consigna, requisitos, oración y todas las claves. `subir_banco_quiz.py` publica solo lo que enumera el manifiesto y no sube si un tema pierde ejercicios respecto a lo publicado, salvo con `--aceptar-caida`.
