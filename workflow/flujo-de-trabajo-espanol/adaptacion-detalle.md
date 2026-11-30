# Detalle de la adaptación al español

Propuesta de cambios sobre el mismo recorrido del código oficial. No aprueba AD-1, AD-2 ni AD-3: en `../arquitectura/producto.md` siguen **por aprobar**.

| Archivo | Rol |
|---|---|
| `hipporag2-flujo.png` | Flujograma adaptado: mismos pasos, flechas y desvíos; en verde lo que se reescribe; en ámbar modelo o umbral |
| `hipporag2-flujo.mmd` | El mismo recorrido, legible por máquina |
| `../flujo-de-trabajo-ingles/hipporag2-flujo.png` | El flujo original, en inglés, del que salió el reconocimiento |
| `../arquitectura/cambios-de-adaptacion.md` | Qué entrega la adaptación y qué falta aprobar |

## Cómo se usó el flujo en inglés

En el flujo en inglés las cajas azules marcaban texto en inglés. Esas cinco cajas son las únicas donde el idioma del prompt afecta el producto sin tocar el método. El resto (hash, aristas, KNN, PageRank, `difflib`) no se traduce.

Este gráfico copia ese recorrido y, en cada caja que importa, dice:

- qué se reescribe en español;
- qué se deja igual porque el código lo busca por nombre;
- a qué adaptación (AD) pertenece.

## Paso a paso: solo lo que cambia de idioma

### Paso 4. NER — AD-2

| | |
|---|---|
| Archivo | `prompts/templates/ner.py` |
| Se reescribe | Instrucción del sistema y el ejemplo one-shot, en español |
| Propuesta de instrucción | “Tu tarea es extraer entidades nombradas del párrafo dado. Responde con una lista JSON de entidades.” |
| Ejemplo | Deja de ser Radio City en inglés. Pasa a un párrafo del dominio del curso, con su lista de entidades |
| Se deja igual | Clave `named_entities`, hueco `${passage}`, orden del mensaje (sistema → ejemplo → pasaje), tope 2048 |
| Por qué importa | Sin esto, las entidades del grafo nacen en inglés aunque el material esté en español |

### Paso 5. Triples — AD-2

| | |
|---|---|
| Archivo | `prompts/templates/triple_extraction.py` |
| Se reescribe | Instrucción RDF y los triples del ejemplo |
| Propuesta de instrucción | “Construye un grafo RDF a partir del pasaje y de la lista de entidades. Responde con una lista JSON de triples.” |
| Reglas que se mantienen (en español) | Al menos una entidad de la lista, de preferencia dos; resolver pronombres al nombre |
| Se deja igual | Clave `triples`, huecos `{passage}` y `{named_entity_json}`, `filter_invalid_triples` (exactamente 3), tope 4096 |
| Aviso | El párrafo del ejemplo está en `ner.py` y este archivo lo importa. Párrafo, entidades y triples se cambian juntos |

### Paso 15. Dos embeddings de la pregunta — AD-2 (si el modelo las usa)

| | |
|---|---|
| Archivo | `prompts/linking.py` |
| Se reescribe | Solo `query_to_fact` y `query_to_passage` |
| Propuesta `query_to_fact` | “Dada una pregunta, recupera hechos en forma de tripletes relevantes para esa pregunta.” |
| Propuesta `query_to_passage` | “Dada una pregunta, recupera documentos relevantes que mejor respondan la pregunta.” |
| Se deja igual | Los nombres de las claves y el molde `Instruct:` / `Query:` |
| Depende de AD-1 | Con `Transformers/…` esas frases se ignoran y no hace falta traducirlas. Con NV-Embed-v2 o un modelo con Instruct, sí |

### Paso 18. Filtro — AD-2

| | |
|---|---|
| Archivo | JSON en español apuntado por `rerank_dspy_file_path` (el parser de `rerank.py` no se toca) |
| Se reescribe | La orden del sistema y los 10 ejemplos, enteros |
| Propuesta de orden | Elegir como máximo 4 hechos de la lista; no inventar; si ninguno sirve, lista vacía |
| Ejemplos | Cada uno: pregunta, hechos de entrada y hechos que deja, todo en español |
| Se deja igual | `[[ ## question ## ]]`, `[[ ## fact_before_filter ## ]]`, `[[ ## fact_after_filter ## ]]`, `[[ ## completed ## ]]`, clave `fact`, tope 512 |
| Aviso | El límite de 4 y la prohibición de inventar no se aflojan. Son la regla del paper |

### Paso 25. Lectura — AD-2

| | |
|---|---|
| Archivos | Nueva plantilla `rag_qa_<nuestro_dataset>` y las líneas de `HippoRAG.qa` que escriben las etiquetas |
| Se reescribe | Sistema, ejemplo one-shot y cuatro etiquetas, en el mismo cambio |
| Propuesta de etiquetas | `Título:` (o el rótulo que se fije), `Pregunta:`, `Pensamiento:`, `Respuesta:` |
| Se deja igual | `qa_top_k = 5`, hueco `${prompt_user}` |
| Aviso | Tres etiquetas las escribe `HippoRAG.py`; la cuarta la busca el paso 26 con `split`. Tienen que ser la misma palabra. Si la plantilla dice `Respuesta:` y el `split` sigue buscando `Answer:`, la respuesta no se parte |

### Paso 26. Respuesta

No es un prompt. Solo cambia a la par del paso 25: si la etiqueta es `Respuesta:`, el `split` busca `Respuesta:`.

## Lo que no se traduce (mismo método)

| Pasos | Motivo |
|---|---|
| 1–3, 6, 9, 10, 12–14, 16, 17, 19–24 | Reciben texto, guardan traza, puntúan o cortan. No hay instrucción en inglés |
| 7 | `text_processing` ya conserva ñ y tildes |
| 8 | Cambia el **modelo** (AD-1), no un prompt |
| 11 | Cambia el **umbral** solo si AD-1 obliga (AD-3); no hay prompt |
| 20b, IRCoT, `ner_query.py` | Mismos desvíos y mismos límites que en el flujo en inglés |

## Fuera de las plantillas, pero obligatorio para REQ-05

- **AD-1.** Embeddings multilingües. Con NV-Embed-v2 el español se codifica peor. Por aprobar.
- **LLM con buen español.** Si la extracción es floja, el grafo sale mal. Se fija antes de indexar.
- **Material y preguntas en español.** Entran por los pasos 1 y 13. No son plantillas del código.
- **AD-3.** Recalibrar el umbral 0,8 solo si cambia el modelo. Por aprobar.

## Qué se obtiene cuando esto esté aprobado y aplicado

El recuperador indexa el material del curso en español y devuelve la respuesta en español, con la fuente del pasaje. El grafo, las semillas y PageRank siguen iguales. La capa de aprendizaje del agente y la interfaz del alumno vienen después.
