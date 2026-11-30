# Borrador: `linking.py` (paso 15, embeddings de la pregunta)

Propuesta para `hipporag/src/hipporag/prompts/linking.py`.

- Se traducen los strings de instrucción al español (mismo sentido).
- Las **claves** del diccionario no cambian.
- `default_instruction` también en español.
- No se edita aún el archivo real; este es solo el borrador.

## Código completo propuesto

```python
def get_query_instruction(linking_method):
    instructions = {
        'ner_to_node': 'Dada una frase, recupera frases sinónimas o relevantes que mejor coincidan con esta frase.',
        'query_to_node': 'Dada una pregunta, recupera frases relevantes que se mencionan en esta pregunta.',
        'query_to_fact': 'Dada una pregunta, recupera hechos en tripletes relevantes que coincidan con esta pregunta.',
        'query_to_sentence': 'Dada una pregunta, recupera oraciones relevantes que mejor respondan a la pregunta.',
        'query_to_passage': 'Dada una pregunta, recupera documentos relevantes que mejor respondan a la pregunta.',
    }
    default_instruction = 'Dada una pregunta, recupera documentos relevantes que mejor respondan a la pregunta.'
    return instructions.get(linking_method, default_instruction)
```

## Notas

| Clave | Inglés (origen) | Español (propuesto) |
|---|---|---|
| `ner_to_node` | Given a phrase, retrieve synonymous or relevant phrases that best match this phrase. | Dada una frase, recupera frases sinónimas o relevantes que mejor coincidan con esta frase. |
| `query_to_node` | Given a question, retrieve relevant phrases that are mentioned in this question. | Dada una pregunta, recupera frases relevantes que se mencionan en esta pregunta. |
| `query_to_fact` | Given a question, retrieve relevant triplet facts that matches this question. | Dada una pregunta, recupera hechos en tripletes relevantes que coincidan con esta pregunta. |
| `query_to_sentence` | Given a question, retrieve relevant sentences that best answer the question. | Dada una pregunta, recupera oraciones relevantes que mejor respondan a la pregunta. |
| `query_to_passage` | Given a question, retrieve relevant documents that best answer the question. | Dada una pregunta, recupera documentos relevantes que mejor respondan a la pregunta. |
| *(default)* | Given a question, retrieve relevant documents that best answer the question. | Dada una pregunta, recupera documentos relevantes que mejor respondan a la pregunta. |

Las claves usadas en el método (`query_to_fact`, `query_to_passage`, etc.) se dejan iguales. Solo cambia el texto que el modelo de embeddings interpreta como instrucción.
