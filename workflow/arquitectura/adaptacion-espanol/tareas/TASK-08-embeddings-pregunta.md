# TASK-08 — Las dos frases del encoder

**Depende de:** TASK-07  
**Archivo:** `../hipporag/src/hipporag/prompts/linking.py`

## Qué cambia

Solo el texto de:

- `query_to_fact`
- `query_to_passage`

En español, mismo sentido: recuperar tripletes relevantes para la pregunta, y documentos que la respondan.

## Qué no cambia

- Los nombres de las claves.
- `ner_to_node`, `query_to_node`, `query_to_sentence` (este camino no las usa; no se reescriben).
- `NVEmbedV2.py`: el molde `Instruct:` / `Query:` se queda.
- El modelo de embeddings. AD-1 no entra en esta tarea. Si más adelante el modelo ignora instrucciones, estas frases no rompen nada.

## Termina cuando

Diff de `linking.py` contra el original solo cambia esas dos cadenas. `NVEmbedV2.py` idéntico. `invariantes.py` en verde.
