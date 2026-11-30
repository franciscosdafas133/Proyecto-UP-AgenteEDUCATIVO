# TASK-06 — NER y triples en español, juntos

**Depende de:** TASK-05  
**Carpeta:** `../hipporag/src/hipporag/prompts/templates/`

## Por qué van juntos

`triple_extraction.py` importa el párrafo y las entidades de `ner.py`. Si se traduce uno solo, el ejemplo del modelo no coincide y la extracción se rompe.

## Archivos

- `ner.py`
- `triple_extraction.py`
- No editar `openie_openai.py` (el parser se queda)

## Qué cambia

- Instrucción NER en español. Misma forma: sistema, un ejemplo, pasaje real.
- Un párrafo de ejemplo del dominio del curso (deja de ser Radio City) y su lista de entidades.
- Instrucción RDF en español, con las mismas reglas: al menos una entidad de la lista, de preferencia dos; pronombres resueltos al nombre.
- Los triples del ejemplo salen de ese mismo párrafo.

## Qué no cambia

- Clave `named_entities` y hueco `${passage}`.
- Clave `triples` y huecos `{passage}`, `{named_entity_json}`.
- Orden del mensaje.
- Topes 2048 y 4096.
- `filter_invalid_triples` (listas de exactamente 3).

## Termina cuando

1. `../invariantes.py` sigue en verde.
2. Diff contra `../../codigo/hipporag/` solo toca estos dos archivos de plantilla.
3. El párrafo, la lista de entidades y los triples describen el mismo ejemplo.
