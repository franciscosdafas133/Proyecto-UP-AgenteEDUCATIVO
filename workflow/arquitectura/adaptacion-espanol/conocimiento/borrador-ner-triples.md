# Borrador AD-2 — NER y extracción de triples (español)

Fecha: 2026-11-13  
Estado: **borrador** — no aplicado a `hipporag/`  
Origen: `prompts/templates/ner.py` y `prompts/templates/triple_extraction.py` (commit `d5c8329`)  
Objetivo: adaptar instrucciones y ejemplo one-shot al español **sin romper parsers** (`named_entities`, `triples`, huecos).

---

## 1) Código completo propuesto — `ner.py`

```python
ner_system = """Tu tarea es extraer entidades nombradas del párrafo dado.
Responde con una lista JSON de entidades.
"""

one_shot_ner_paragraph = """Facultad de Ingeniería
La Facultad de Ingeniería de la Universidad del Pacífico abrió su programa de maestría en Ciencia de Datos el 15 de marzo de 2022.
El programa se imparte en español e inglés.
En agosto de 2023 la facultad lanzó el portal AprendizajeUP.edu.co, que ofrece material de cursos, videos, ejercicios y otras herramientas de apoyo académico.
"""


one_shot_ner_output = """{"named_entities":
    ["Facultad de Ingeniería", "Universidad del Pacífico", "15 de marzo de 2022", "Ciencia de Datos", "español", "inglés", "agosto de 2023", "AprendizajeUP.edu.co"]
}
"""


prompt_template = [
    {"role": "system", "content": ner_system},
    {"role": "user", "content": one_shot_ner_paragraph},
    {"role": "assistant", "content": one_shot_ner_output},
    {"role": "user", "content": "${passage}"}
]
```

---

## 2) Código completo propuesto — `triple_extraction.py`

```python
from .ner import one_shot_ner_paragraph, one_shot_ner_output
from ...utils.llm_utils import convert_format_to_template

ner_conditioned_re_system = """Tu tarea es construir un grafo RDF (Resource Description Framework) a partir de los pasajes dados y las listas de entidades nombradas.
Responde con una lista JSON de triples, donde cada triple representa una relación en el grafo RDF.

Presta atención a los siguientes requisitos:
- Cada triple debe contener al menos una, pero preferiblemente dos, de las entidades nombradas de la lista de cada pasaje.
- Resuelve con claridad los pronombres a sus nombres específicos para mantener la precisión.

"""


ner_conditioned_re_frame = """Convierte el párrafo en un diccionario JSON; debe tener una lista de entidades nombradas y una lista de triples.
Párrafo:
```
{passage}
```

{named_entity_json}
"""


ner_conditioned_re_input = ner_conditioned_re_frame.format(passage=one_shot_ner_paragraph, named_entity_json=one_shot_ner_output)


ner_conditioned_re_output = """{"triples": [
            ["Facultad de Ingeniería", "pertenece a", "Universidad del Pacífico"],
            ["Facultad de Ingeniería", "abrió", "programa de maestría en Ciencia de Datos"],
            ["programa de maestría en Ciencia de Datos", "se abrió el", "15 de marzo de 2022"],
            ["programa de maestría en Ciencia de Datos", "se imparte en", "español"],
            ["programa de maestría en Ciencia de Datos", "se imparte en", "inglés"],
            ["Facultad de Ingeniería", "lanzó", "AprendizajeUP.edu.co"],
            ["AprendizajeUP.edu.co", "se lanzó en", "agosto de 2023"],
            ["AprendizajeUP.edu.co", "es", "portal"],
            ["AprendizajeUP.edu.co", "ofrece", "material de cursos"],
            ["AprendizajeUP.edu.co", "ofrece", "videos"],
            ["AprendizajeUP.edu.co", "ofrece", "ejercicios"]
    ]
}
"""


prompt_template = [
    {"role": "system", "content": ner_conditioned_re_system},
    {"role": "user", "content": ner_conditioned_re_input},
    {"role": "assistant", "content": ner_conditioned_re_output},
    {"role": "user", "content": convert_format_to_template(original_string=ner_conditioned_re_frame, placeholder_mapping=None, static_values=None)}
]
```

---

## Checklist: lo que NO se tradujo

| Elemento | Motivo |
|---|---|
| Clave JSON `named_entities` | El parser en `openie_openai.py` la busca por nombre exacto |
| Clave JSON `triples` | El parser de triples la busca por nombre exacto |
| Hueco `${passage}` en `ner.py` | Contrato de la plantilla NER |
| Huecos `{passage}` y `{named_entity_json}` en el frame de triples | Contrato de `convert_format_to_template` / formateo |
| Nombres de variables Python (`ner_system`, `one_shot_ner_*`, `prompt_template`, `ner_conditioned_re_*`, etc.) | Código interno; no son texto del LLM |
| Import `from .ner import one_shot_ner_paragraph, one_shot_ner_output` | Enlace obligatorio entre plantillas |
| Import `from ...utils.llm_utils import convert_format_to_template` | Utilidad del framework |
| Estructura de `prompt_template` (system → user ejemplo → assistant ejemplo → user real) | Contrato de mensajes chat |
| Acrónimo `RDF` y expansión inglesa `(Resource Description Framework)` | Término técnico estándar del paper/código; se deja igual que el original |
| Formato JSON (`{...}`, `[...]`, comillas) | Serialización que consumen los parsers |
| Nombres propios del ejemplo (`Universidad del Pacífico`, `AprendizajeUP.edu.co`, etc.) | Entidades del dominio; no son instrucciones |

### Equivalencias de instrucciones (sí traducidas)

| Original (EN) | Propuesto (ES) |
|---|---|
| extract named entities / JSON list of entities | extraer entidades nombradas / lista JSON de entidades |
| construct an RDF graph… / JSON list of triples | construir un grafo RDF… / lista JSON de triples |
| at least one, but preferably two, of the named entities | al menos una, pero preferiblemente dos, de las entidades nombradas |
| Clearly resolve pronouns to their specific names | Resuelve con claridad los pronombres a sus nombres específicos |
| Convert the paragraph into a JSON dict… | Convierte el párrafo en un diccionario JSON… |
| Predicados del ejemplo (`located in`, `plays songs in`, …) | Predicados en español natural (`pertenece a`, `se imparte en`, `lanzó`, `ofrece`, …) |
