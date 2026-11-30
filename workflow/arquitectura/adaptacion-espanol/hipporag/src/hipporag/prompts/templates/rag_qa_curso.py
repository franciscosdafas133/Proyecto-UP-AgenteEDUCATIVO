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
