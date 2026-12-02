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
