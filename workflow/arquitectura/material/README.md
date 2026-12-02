# Material del curso

Fuente original (PDF) en `fuente/`. Aquí se preparan los pasajes que luego recibe HippoRAG con `index(docs)`.

## Estado

- Fuente: `fuente/material-nivelacion-2026-1.pdf` (Nivelación 2026-1, 168 páginas).
- Texto: `extraido/paginas.jsonl` (168 páginas del PDF).
- Pasajes: `extraido/corpus-grafo.jsonl` (194, de la página 5 a la 167).
- OpenIE de los 194: `extraido/openie-corpus.json`.
- Grafo de la indexación: `extraido/grafo-completo.json`. 1278 nodos y 15869 aristas (relación, contexto y sinonimia con umbral 0,8).
- Embeddings: `gemini-embedding-001`. Informe: `informe-indexacion.md`.
- Recuperación: pendiente.

## Qué falta al armar el corpus

1. Extraer texto del PDF.
2. Segmentar en pasajes (HippoRAG no divide solo).
3. Poner título + cuerpo por pasaje (`title\ntext`).
4. Guardar la lista de pasajes (p. ej. JSON/JSONL) con `source_id` para trazabilidad.
