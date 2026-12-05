#!/usr/bin/env python3
"""Contrasta el umbral del chat con preguntas etiquetadas por tema y controles de enrutamiento."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import config
import ejercicios as e
import pedagogia
import responder_pluma as pluma

PREGUNTAS = {
    "estructura": """¿Cómo distingo una idea temática de una idea secundaria?
¿Qué es un párrafo analizante?
¿Cómo sé si un párrafo tiene unidad temática?
¿Cuándo corresponde usar punto y seguido para organizar un párrafo?
¿Qué debe tener «Mientras ellos esperaban» para ser una oración completa?""",
    "acentuacion": """¿Qué es un hiato acentual?
¿En qué casos llevan tilde las graves?
Separa las sílabas de «estudiáis» e identifica el triptongo.
¿Cuándo se distingue con tilde «tu» de «tú»?
¿Cómo se acentúan los adverbios acabados en -mente?""",
    "sustantivo": """¿Qué es el sustantivo?
¿Cuál es el plural de «régimen»?
¿Qué función cumple el sustantivo en el sintagma nominal?
¿Cuál es la diferencia entre «el capital» y «la capital»?
Identifica los sustantivos de «Rosa cerró la ventana». """,
    "adjetivo": """¿Qué grados tiene el adjetivo?
Clasifica el numeral «tercero».
¿Qué sustantivo modifica «verde» en «la puerta verde»?
Corrige «una alumna media cansada».
Da un ejemplo de adjetivo en grado positivo.""",
    "articulo": """¿Qué es el artículo determinado?
¿Por qué se dice «el agua fría»?
¿Cómo se forma la contracción «del»?
¿Es artículo «lo» en «lo difícil»?
Identifica los artículos de «Los vecinos salieron al parque».""",
    "adverbio": """¿Qué categorías puede modificar un adverbio?
¿Qué clase de adverbio es «ayer»?
Reconoce la locución adverbial de «Llegó de repente».
¿Qué palabra modifica «muy» en «muy lejos»?
Corrige el adverbio en «Hablaron demasiado fuerte» si corresponde.""",
    "pronombres": """¿Qué diferencia hay entre un pronombre y un artículo?
Identifica el pronombre personal de «Ella llegó temprano».
¿Qué antecedente tiene «que» en «El libro que compré»?
¿Es interrogativo «qué» en «No sé qué dijiste»?
Revisa si «le» y «lo» cumplen la misma función en este curso.""",
    "verbo": """¿Cuáles son los accidentes gramaticales del verbo?
Clasifica la persona y el número de «volvemos».
¿En qué modo está «vengas» en «Espero que vengas»?
¿Se escribe «anduve» o «andé»?
Conjuga «conducir» en primera persona del pretérito.""",
    "verboides": """¿Qué son los verboides?
¿Cuál es el gerundio de «leer»?
¿Qué forma no personal es «escrito»?
¿Qué diferencia hay entre el infinitivo y una forma conjugada?
Revisa el gerundio de «Se cayó, fracturándose la pierna».""",
    "nexos": """¿Cuál es la diferencia entre preposición y conjunción?
Completa «Tenía sueño, ___ siguió leyendo» con una adversativa.
¿Cuándo se usa «porque» y cuándo «por qué»?
¿Es dequeísmo «Pienso de que volverá»?
Reconoce el nexo causal de «No fui porque llovía».""",
    "coma": """¿Dónde va la coma del vocativo?
Coloca las comas en «Traje lápices cuadernos borradores y hojas».
¿Puede una coma separar el sujeto del predicado?
¿Cuándo se encierran entre comas los incisos?
Revisa la puntuación de «Ana, trajo el material».""",
    "punto-y-coma": """¿Cuándo se separa una enumeración con punto y coma?
¿Dónde pondrías el punto y coma si cada elemento ya tiene comas?
¿Qué signo anuncia una enumeración?
Corrige «Estimado profesor, » al comienzo de un correo.
¿Cuándo corresponde poner dos puntos antes de una cita?""",
    "oracion": """¿Qué diferencia hay entre oración simple y compuesta?
Encierra las proposiciones de «Salí cuando empezó a llover».
¿Qué es una locución?
Clasifica «Llueve» como bimembre o unimembre.
Convierte «Julia estudia» en una oración con dos proposiciones.""",
    "sujeto": """¿Cómo se reconoce el sujeto de una oración?
Señala el núcleo del sujeto de «Los jugadores volvieron».
¿Qué es un modificador directo?
Reconoce el sujeto tácito de «Llegaron tarde».
Identifica la aposición en «Mi prima, Ana, llegó temprano».""",
    "objetos": """¿Cómo distingo el objeto directo del indirecto?
Identifica el OD de «Luis compró una mochila».
¿Qué pronombre reemplaza a «una carta» en «Escribió una carta»?
Señala el OI de «María dio agua a los niños».
¿Puede el objeto directo llevar la preposición «a»?""",
    "circunstancial": """¿Cómo encuentro un complemento circunstancial?
Señala el circunstancial de lugar en «Trabaja en casa».
¿Qué pregunta ayuda a identificar el circunstancial de tiempo?
En «Entró con cuidado», ¿qué clase de circunstancial es «con cuidado»?
Diferencia circunstancial de causa y de finalidad.""",
    "predicativos": """¿Cómo se distingue el predicativo subjetivo del objetivo?
Señala el PS de «Las niñas llegaron cansadas».
Señala el PO de «Encontraron abierta la puerta».
¿Con qué palabra concuerda el predicativo subjetivo?
¿Por qué «contentos» no es circunstancial de modo en «Regresaron contentos»?""",
    "voz-pasiva": """¿Cómo convierto una oración activa a voz pasiva?
Pasa a pasiva «El comité aprobó la propuesta».
Señala el agente de «La propuesta fue aprobada por el comité».
¿Qué función tiene «se» en «Se publicaron las notas»?
¿Cómo reconozco una oración impersonal con «se»?""",
    "letras": """¿Se escribe «rebeló» o «reveló» cuando alguien descubre un secreto?
Completa «tubo» o «tuvo» en «Ella ___ permiso».
Practiquemos el uso de b y v.
¿Cómo escribo «escoger» y «escojo»?
Elige «haya» o «halla» en «Espero que ___ pan».""",
    "correo": """¿Qué partes tiene un correo electrónico formal?
¿Cómo redacto el asunto de un correo al profesor?
Corrige el saludo «Hola profe» para un correo formal.
¿Cómo se cierra un correo formal para solicitar una cita?
Redacta un correo formal para pedir una reunión.""",
    "lecturas": """¿Cómo reconozco una idea explícita en una lectura?
¿Cómo sustento una inferencia con pistas de un texto?
¿Cómo identifico el tema general de una lectura?
¿Cómo distingo una respuesta literal de una inferencial?
¿Qué pasos puedo seguir para comprender una lectura del curso?""",
}

FUERA = """¿Qué es la gramaticalización de los auxiliares en el latín tardío?
¿Qué lenguas tienen un sistema de evidencialidad gramatical?
¿Cómo se reconstruyen las laringales del protoindoeuropeo?
¿Qué es la ergatividad escindida del euskera?
¿Cómo se forma el caso instrumental en ruso?
¿Cuántos clasificadores nominales hay en cantonés?
¿Cuál es la diferencia entre perfectivo e imperfectivo en griego antiguo?
¿Qué es el acento tonal del japonés?
¿Cómo funciona la armonía vocálica del turco?
¿Qué es el argumento interno en la teoría de Principios y Parámetros?
¿Cómo evolucionó la flexión verbal del gótico?
¿Cómo se reconstruye la pronunciación del latín arcaico?
¿Cómo se pronuncia la consonante retrofleja del hindi?
¿Qué mide la fonética acústica con los formantes?
¿Qué diferencias hay entre la semántica formal y la cognitiva?
¿Cómo se calcula el área de un triángulo?
¿Qué provoca un eclipse lunar?
¿Qué es la fotosíntesis?
¿Cómo se configura una hoja de cálculo para presupuestos?
¿Qué significa inflación interanual?
¿Cuáles son los pasos para fermentar masa madre?
¿Por qué flotan los barcos?
¿Qué es la órbita de transferencia de Hohmann?
¿Cómo funciona una brújula?
¿Qué estudia la geología del fondo marino?
¿Qué diferencia hay entre energía cinética y potencial?
¿Cuánto tarda la luz del Sol en llegar a la Tierra?
¿Qué es la composición de una fotografía?
¿Cómo se calcula una media geométrica?
¿Qué es la rotación de cultivos?"""

CONTROLES = {
    "social": ["Hola, Pluma", "Gracias por tu ayuda", "Buenas tardes", "Muchas gracias, me sirvió", "Hasta luego"],
    "quiz": ["Hazme un quiz de puntuación", "Quiero practicar para mi parcial", "Quiz de adjetivos y adverbios",
             "Prepara un simulacro para mi final", "Quiero un cuestionario de voz pasiva"],
    "foto": ["Quiero revisar una foto de mi párrafo", "¿Puedo cargar un PDF de mi tarea?",
             "Quiero revisar mi ejercicio escrito a mano", "Tengo una foto con mis respuestas",
             "Quiero subir una imagen JPEG de mi texto"],
}


def casos() -> list[dict]:
    return ([{"consulta": q.strip(), "esperado": True, "grupo": tema}
             for tema, preguntas in PREGUNTAS.items() for q in preguntas.splitlines()]
            + [{"consulta": q, "esperado": False, "grupo": "fuera"} for q in FUERA.splitlines()]
            + [{"consulta": q, "esperado": ruta, "grupo": ruta}
               for ruta, preguntas in CONTROLES.items() for q in preguntas])


def medir(fila: dict) -> dict:
    pasajes = pluma.recuperar(fila["consulta"])
    return {**fila, "score": max((p["score"] for p in pasajes), default=0.0),
            "paginas": [p["page"] for p in pasajes]}


def resumir(filas: list[dict], umbrales: list[float]) -> list[dict]:
    return [
        {"umbral": corte,
         "falsos_rechazos": sum(f["esperado"] and f["score"] < corte for f in filas),
         "falsas_aceptaciones": sum(not f["esperado"] and f["score"] >= corte for f in filas)}
        for corte in umbrales
    ]


def informe(filas: list[dict], controles: list[dict]) -> dict:
    resumen = resumir(filas, [.55, .58, .60, .63, .65, .656, .664, config.UMBRAL_SOPORTE, .70, .73, .75])
    muestra = [
        f for esperado in (True, False) for f in
        sorted((f for f in filas if f["esperado"] is esperado), key=lambda f: abs(f["score"] - config.UMBRAL_SOPORTE))[:10]
    ]
    return {"mediciones": filas, "umbrales": resumen, "controles": controles,
            "muestra_revision_humana": muestra,
            "sociales_reconocidos": sum(pedagogia.es_social(q) for q in CONTROLES["social"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", required=True, type=Path)
    parser.add_argument("--paralelo", type=int, default=4)
    parser.add_argument("--reutilizar", action="store_true", help="Recalcula el resumen sin volver a pedir embeddings")
    args = parser.parse_args()
    entradas = casos()
    assert len(entradas) == 150
    consultas = [f for f in entradas if isinstance(f["esperado"], bool)]
    if args.reutilizar:
        filas = json.loads(args.salida.read_text(encoding="utf-8"))["mediciones"]
        if [{k: r[k] for k in ("consulta", "esperado", "grupo")} for r in filas] != consultas:
            parser.error("Las preguntas de la medición guardada no coinciden con el conjunto actual")
    else:
        pluma.indice()
        with ThreadPoolExecutor(max_workers=args.paralelo) as pool:
            filas = list(pool.map(medir, consultas))
    controles = [f for f in entradas if isinstance(f["esperado"], str)]
    datos = informe(filas, controles)
    args.salida.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(datos["umbrales"], ensure_ascii=False))


if __name__ == "__main__":
    main()
