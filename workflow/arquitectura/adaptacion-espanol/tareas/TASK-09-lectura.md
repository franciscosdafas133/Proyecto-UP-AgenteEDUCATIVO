# TASK-09 — Lectura en español, etiquetas y split a la vez

**Depende de:** TASK-08  
**Carpeta:** `../hipporag/src/hipporag/`

## Por qué es una sola tarea

Tres etiquetas las escribe `HippoRAG.qa` y la cuarta la busca `split`. Si la plantilla dice `Respuesta:` y el split sigue en `Answer:`, la respuesta sale cruda.

## Qué cambia, en el mismo cambio

1. Nueva plantilla `prompts/templates/rag_qa_<nuestro_dataset>.py` (no borrar `rag_qa_musique.py`: queda de respaldo del original).
2. Sistema en español: analizar pasajes, razonar, cerrar con una respuesta corta.
3. Un ejemplo one-shot en español, misma estructura.
4. Etiquetas únicas, las cuatro iguales en plantilla, en el armado del mensaje y en el split. Propuesta: `Título:`, `Pregunta:`, `Pensamiento:`, `Respuesta:`.
5. En `HippoRAG.py`, solo las líneas que escriben `Wikipedia Title:`, `Question:`, `Thought:` y el `split('Answer:')`.

## Qué no cambia

- `qa_top_k = 5` (no leer los 200).
- Hueco `${prompt_user}`.
- El grafo, PageRank, el filtro, NER y triples ya hechos.
- No activar IRCoT (`max_qa_steps` sigue en 1).

## Termina cuando

La palabra del cierre de la plantilla es la misma que la del `split`. `qa_top_k` sigue en 5. `invariantes.py` en verde (hay que actualizar la comprobación del split a la etiqueta nueva, sin quitar el resto de invariantes).
