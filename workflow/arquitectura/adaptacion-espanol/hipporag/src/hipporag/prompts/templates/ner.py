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
