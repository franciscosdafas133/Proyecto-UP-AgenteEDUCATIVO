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
    
