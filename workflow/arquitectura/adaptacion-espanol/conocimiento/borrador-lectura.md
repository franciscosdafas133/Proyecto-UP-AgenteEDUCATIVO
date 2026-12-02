# Borrador: lectura QA en español (paso 25–26)

Propuesta para una plantilla nueva `rag_qa_curso.py` (mismo esquema que `rag_qa_musique.py`) y los cambios concretos en `HippoRAG.py` que deben ir **junto** con ella.

No se editan aún los archivos reales; este es solo el borrador.

**Aviso:** la plantilla y el `split` de `HippoRAG.py` **DEBEN** usar la misma palabra `Respuesta:`. Si solo se traduce la plantilla y el corte sigue siendo `Answer:`, la respuesta no se parte.

---

## 1) Código completo propuesto: `rag_qa_curso.py`

Ubicación prevista: `hipporag/src/hipporag/prompts/templates/rag_qa_curso.py`

```python
# Plantilla de lectura QA para material del curso (español).
# Mismo esquema que rag_qa_musique.py: system, one-shot, ${prompt_user}.

one_shot_rag_qa_docs = (
    """Título: La célula\nLa célula es la unidad básica de la vida. Los organismos unicelulares están formados por una sola célula; los pluricelulares, por muchas.\n"""
    """Título: Mitocondrias\nLas mitocondrias producen la mayor parte de la energía de la célula en forma de ATP mediante la respiración celular.\n"""
    """Título: Núcleo celular\nEl núcleo almacena el material genético (ADN) y controla las actividades de la célula.\n"""
)

one_shot_ircot_demo = (
    f'{one_shot_rag_qa_docs}'
    '\n\nPregunta: '
    f"¿Qué organelo produce la mayor parte de la energía de la célula?"
    '\nPensamiento: '
    f"Según el pasaje de Mitocondrias, las mitocondrias producen la mayor parte de la energía de la célula en forma de ATP. Así que la respuesta es: las mitocondrias."
    '\n\n'
)

rag_qa_system = (
    'Como asistente avanzado de comprensión lectora, tu tarea es analizar con rigor pasajes de texto y las preguntas correspondientes. '
    'Tu respuesta empieza después de "Pensamiento: ", donde desglosas de forma metódica el razonamiento que te lleva a las conclusiones. '
    'Concluye con "Respuesta: " para presentar una respuesta concisa y definitiva, sin elaboraciones adicionales.'
)

one_shot_rag_qa_input = (
    f"{one_shot_rag_qa_docs}"
    "\n\nPregunta: "
    "¿Qué organelo produce la mayor parte de la energía de la célula?"
    '\nPensamiento: '
)

one_shot_rag_qa_output = (
    "Según el pasaje de Mitocondrias, las mitocondrias producen la mayor parte de la energía de la célula en forma de ATP. "
    "\nRespuesta: las mitocondrias."
)

prompt_template = [
    {"role": "system", "content": rag_qa_system},
    {"role": "user", "content": one_shot_rag_qa_input},
    {"role": "assistant", "content": one_shot_rag_qa_output},
    {"role": "user", "content": "${prompt_user}"}
]
```

### Etiquetas exactas (español)

| Inglés (musique / HippoRAG) | Español (curso) |
|---|---|
| `Wikipedia Title:` | `Título:` |
| `Question:` | `Pregunta:` |
| `Thought:` | `Pensamiento:` |
| `Answer:` | `Respuesta:` |

---

## 2) Ejemplo one-shot (resumen)

- **Pasajes:** La célula; Mitocondrias; Núcleo celular (cortos, en español).
- **Pregunta:** ¿Qué organelo produce la mayor parte de la energía de la célula?
- **Pensamiento:** Según el pasaje de Mitocondrias… Así que la respuesta es: las mitocondrias.
- **Respuesta:** las mitocondrias.

---

## 3) Cuatro cambios before → after

Tres líneas en `HippoRAG.py` y el sistema de la plantilla. Deben aplicarse juntos.

### Línea 1145 — prefijo del pasaje

**Before:**
```python
prompt_user += f'Wikipedia Title: {passage}\n\n'
```

**After:**
```python
prompt_user += f'Título: {passage}\n\n'
```

### Línea 1146 — pregunta y pensamiento

**Before:**
```python
prompt_user += 'Question: ' + query_solution.question + '\nThought: '
```

**After:**
```python
prompt_user += 'Pregunta: ' + query_solution.question + '\nPensamiento: '
```

### Línea 1169 — corte de la respuesta (paso 26)

**Before:**
```python
pred_ans = response_content.split('Answer:')[1].strip()
```

**After:**
```python
pred_ans = response_content.split('Respuesta:')[1].strip()
```

### Sistema de la plantilla (`rag_qa_curso.py`, no musique)

**Before** (`rag_qa_musique.py`):
```python
rag_qa_system = (
    'As an advanced reading comprehension assistant, your task is to analyze text passages and corresponding questions meticulously. '
    'Your response start after "Thought: ", where you will methodically break down the reasoning process, illustrating how you arrive at conclusions. '
    'Conclude with "Answer: " to present a concise, definitive response, devoid of additional elaborations.'
)
```

**After** (`rag_qa_curso.py`):
```python
rag_qa_system = (
    'Como asistente avanzado de comprensión lectora, tu tarea es analizar con rigor pasajes de texto y las preguntas correspondientes. '
    'Tu respuesta empieza después de "Pensamiento: ", donde desglosas de forma metódica el razonamiento que te lleva a las conclusiones. '
    'Concluye con "Respuesta: " para presentar una respuesta concisa y definitiva, sin elaboraciones adicionales.'
)
```

Para que HippoRAG cargue esta plantilla, `global_config.dataset` debe ser `curso` (así `rag_qa_{dataset}` → `rag_qa_curso`). Si no, cae al fallback de musique (inglés).

---

## 4) Aviso (obligatorio)

**Plantilla y `split` DEBEN usar la misma palabra `Respuesta:`.**

- El sistema y el one-shot cierran con `Respuesta:`.
- `HippoRAG.py` parte con `response_content.split('Respuesta:')`.
- Si la plantilla dice `Respuesta:` y el código sigue con `Answer:` (o al revés), la extracción falla y se guarda la respuesta cruda.
