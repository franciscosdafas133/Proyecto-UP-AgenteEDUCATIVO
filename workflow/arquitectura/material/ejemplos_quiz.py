"""Ejercicios originales de formatos en que el borrador necesita más cobertura."""

from ejercicios import preparar
from acentuacion import sin_tildes, verificar_palabra


def puntuacion(tema, consigna, ejemplos, signos):
    for marcado in ejemplos:
        partes = marcado.split("|")
        posicion = 0
        solucion = {}
        for segmento, signo in zip(partes, signos):
            posicion += len(segmento.split())
            solucion[str(posicion)] = signo
        yield preparar({"formato": "puntuacion", "enunciado": consigna,
                        "texto": " ".join(" ".join(p.split()) for p in partes),
                        "soluciones": [solucion], "explicacion": consigna}, tema)


def campos(tema, formato, consigna, ejemplos):
    for texto, solucion in ejemplos:
        yield preparar({"formato": formato, "enunciado": consigna, "texto": texto,
                        "campos": [{"etiqueta": "Respuesta"}], "soluciones": [{"0": solucion}],
                        "explicacion": consigna}, tema)


def redacciones(tema):
    if tema == "correo":
        temas = [
            ("El aula asignada para el taller está ocupada. Escribe a la coordinadora para solicitar otra aula.",
             "Precisa la fecha, el horario y el número de participantes."),
            ("El enlace para entregar una tarea no está disponible. Escribe al docente para pedir una alternativa.",
             "Indica qué tarea intentaste entregar y cuándo detectaste el problema."),
            ("No puedes asistir a la asesoría del miércoles. Escribe al tutor para reprogramarla.",
             "Propón dos horarios e indica el tema de la asesoría."),
        ]
        for contexto, requisito in temas:
            yield preparar({
                "formato": "redaccion", "texto": contexto,
                "enunciado": requisito + " Incluye asunto, saludo, cuerpo y despedida formal.",
                "rubrica": ["Organización del correo y claridad del motivo",
                            "Elementos del correo y datos que solicita la consigna",
                            "Registro formal, signos y ortografía trabajados en el curso"],
            }, tema)
    if tema in ("estructura", "repaso"):
        temas = [
            "La biblioteca abrió un espacio de lectura en silencio. En la primera semana aumentó la asistencia y se redujeron las interrupciones.",
            "La asociación vecinal instaló puntos de reciclaje cerca del mercado. Los primeros días se recogieron botellas y papeles de muchos puestos.",
            "El centro cultural ofreció talleres gratuitos en el parque. Varias familias se inscribieron al enterarse por el mural del barrio.",
            "El instituto habilitó un comedor con depósitos reutilizables. Durante el primer mes disminuyó el uso de envases desechables.",
        ]
        for texto in temas:
            yield preparar({
                "formato": "redaccion", "texto": texto,
                "enunciado": "Redacta un párrafo analizante de cinco o seis oraciones sobre lo sucedido. "
                             "Presenta la idea principal en la primera oración y desarrolla dos ideas secundarias. "
                             "Incluye una palabra con hiato acentual y un adjetivo en grado positivo. Señala ambas palabras entre corchetes.",
                "rubrica": ["Comprensión del texto y organización del párrafo analizante",
                            "Extensión, dos ideas secundarias y marcas gramaticales solicitadas",
                            "Acentuación, puntuación y normas trabajadas en clase"],
            }, tema)


def candidatos(tema):
    if tema == "coma":
        yield from puntuacion(tema, "Delimita el vocativo con comas.", [
            "No olvides| Mariela| reservar el aula.", "Avísame| Roberto| si cambia la hora.",
            "Llévame| Teresa| a la entrada principal.", "No salgas| Luis| hasta que pare la lluvia.",
            "Prepara| Daniel| los materiales para mañana.", "Revisa| Mariana| la fecha del encuentro.",
            "Mándame| Alejandra| el comprobante.", "Apaga| Gonzalo| las luces del salón.",
            "Te llamo| Sara| cuando llegue a casa.", "Lee| Lucía| el primer capítulo.",
            "Pásame| Diego| las llaves de la oficina.", "Espera| Raquel| en la puerta del teatro.",
            "Anota| Miguel| el número de placa.",
        ], ",,")
        yield from puntuacion(tema, "Añade las comas que separan los elementos de la enumeración.", [
            "La cocina tenía tazas| platos| cucharas y vasos.", "En el bolso guardó llaves| monedas| recibos y notas.",
            "El mural combina azul| verde| amarillo y rojo.", "El trabajo incluye figuras| mapas| cuadros e ilustraciones.",
            "El huerto tiene tomates| cebollas| pepinos y zanahorias.",
            "En el taller trabajan pintores| ceramistas| fotógrafos y músicos.",
            "Recorrieron valles| quebradas| bosques y playas.", "Trajo libretas| tijeras| reglas y papeles.",
        ], ",,")
    if tema == "punto-y-coma":
        yield from puntuacion(tema, "Pon punto y coma antes del conector «sin embargo» y coma después.", [
            "El tren salió con retraso| sin embargo| los pasajeros llegaron a tiempo.",
            "Nadie conocía el camino| sin embargo| el grupo no se perdió.",
            "La sala era pequeña| sin embargo| todos encontraron asiento.",
            "El ensayo fue breve| sin embargo| alcanzó para corregir el final.",
            "La primera ruta quedó cerrada| sin embargo| los ciclistas hallaron otra salida.",
            "El archivo pesaba mucho| sin embargo| se abrió rápidamente.",
            "No quedó pan en la tienda| sin embargo| todavía vendían galletas.",
            "La función empezó tarde| sin embargo| terminó a la hora prevista.",
            "El resultado sorprendió al equipo| sin embargo| coincidía con las mediciones.",
            "La oficina estaba cerrada| sin embargo| respondieron el mensaje.",
        ], ";,")
        yield from puntuacion(tema, "Coloca dos puntos para introducir la enumeración anunciada.", [
            "Lleva estos tres útiles| regla, lápiz y cartulina.",
            "Recibió tres documentos| una ficha, un recibo y una constancia.",
            "Compraron tres frutas| naranjas, manzanas y plátanos.",
            "El curso tiene tres módulos| redacción, ortografía y sintaxis.",
            "Para ordenar el informe usaron tres recursos| tablas, gráficos y ejemplos.",
            "Revisa especialmente tres asuntos| la fecha, la dirección y la firma.",
        ], ":")
    if tema == "acentuacion":
        palabras = ["bahía", "oído", "ataúd", "baúl", "maíz", "raíz", "reúne", "búho",
                    "pelícano", "cámara", "célebre", "brújula", "fósforo", "relámpago", "azúcar"]
        comprobadas = [(sin_tildes(p), p) for p in palabras if verificar_palabra(sin_tildes(p), p)[0]]
        yield from campos(tema, "texto", "Escribe la palabra con la tilde que le corresponde.", comprobadas)
    if tema == "estructura":
        yield from campos(tema, "texto", "¿Cuántas oraciones tiene el párrafo? Escribe el número en cifras.", [
            ("El portero abrió la puerta. Los vecinos pasaron al patio.", "2"),
            ("La encargada colgó el aviso. Una alumna lo leyó. Luego se lo contó al grupo.", "3"),
            ("Las luces se apagaron. El público guardó silencio. Los músicos entraron. El concierto empezó.", "4"),
            ("El barrio organizó una feria. Allí vendieron libros y plantas.", "2"),
            ("Las calles estaban vacías. El bus pasó a la hora prevista. Los pasajeros bajaron en la plaza.", "3"),
            ("El mensajero llamó al timbre. Nadie abrió. Dejó una nota. Después siguió su ruta.", "4"),
            ("El equipo reservó la cancha. Todos llegaron con tiempo.", "2"),
            ("La lluvia inundó el patio. El director suspendió el recreo. Los profesores guiaron a sus grupos.", "3"),
        ])
    if tema == "voz-pasiva":
        yield from campos(tema, "texto", "Transforma a voz pasiva con «ser» y conserva el complemento agente.", [
            ("La comisión revisó el reglamento.", "El reglamento fue revisado por la comisión."),
            ("El jurado eligió a la ganadora.", "La ganadora fue elegida por el jurado."),
            ("La arquitecta diseñó la biblioteca.", "La biblioteca fue diseñada por la arquitecta."),
            ("Los técnicos instalaron el equipo.", "El equipo fue instalado por los técnicos."),
            ("El editor corrigió los encabezados.", "Los encabezados fueron corregidos por el editor."),
        ])
