#!/usr/bin/env python3
"""Práctica socrática sin red: ramas, escalera, bloqueo sin intento y que nada revele antes de tiempo."""

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import socratico as s

PASAJE = (
    "El sujeto es la palabra o grupo de palabras que concuerda en número y persona con el verbo. "
    "Para reconocerlo, se cambia el número del verbo y se observa qué palabra cambia con él. "
    "El sujeto puede ir antes o después del verbo."
)
FUENTES = [{"page": 98, "title": "Sujeto", "text": PASAJE}]


def item_crudo(pregunta: str, idea: str, claves: list[str]) -> dict:
    return {
        "pregunta": pregunta,
        "reformulacion": "¿Con qué palabra concuerda el verbo?",
        "idea": idea,
        "partes": [
            {"texto": "identifica el sujeto", "claves": claves, "pregunta": "¿Qué cambia si pones el verbo en singular?"},
            {"texto": "justifica por la concordancia", "claves": ["concuerda", "concordancia", "numero"], "pregunta": "¿Por qué lo sabes?"},
        ],
        "errores": [{"texto": "cree que el sujeto es quien siente", "claves": ["hermano"], "repregunta": "¿El verbo concuerda con «hermano»?"}],
        "hueco": "El sujeto es ___ porque concuerda con el verbo.",
        "pista": "Fíjate en el número del verbo.",
        # La correcta responde la pregunta entera: toca una clave de cada parte (E6).
        "opciones": [
            f"El sujeto es «{claves[0] if claves else 'ese'}» porque concuerda con el verbo.",
            "El sujeto es quien siente.",
            "El sujeto va siempre primero.",
        ],
        "correcta": 0,
        "frase": "El sujeto es la palabra o grupo de palabras que concuerda en número y persona con el verbo.",
    }


CRUDO = {
    "casos": [
        {
            "principal": item_crudo("«A mi hermano le encantan las novelas.» ¿Cuál es el sujeto?", "Las novelas, porque concuerdan con encantan.", ["novelas"]),
            "comprobacion": item_crudo("«Me preocupa tu silencio.» ¿Cuál es el sujeto?", "Tu silencio, porque concuerda con preocupa.", ["silencio"]),
        },
        {
            "principal": item_crudo("«Llegaron los invitados.» ¿Cuál es el sujeto?", "Los invitados, porque concuerdan con llegaron.", ["invitados"]),
            "comprobacion": item_crudo("«Se venden casas.» ¿Cuál es el sujeto?", "Casas, porque concuerda con venden.", ["casas"]),
        },
    ],
    "cierre": item_crudo("Explica cómo reconoces el sujeto y escribe un ejemplo propio.", "Se cambia el número del verbo y se ve qué palabra cambia con él.", ["cambia", "verbo"]),
}
TEMA = {"id": "sujeto", "nombre": "Sujeto", "desde": 98, "hasta": 103}


def banco() -> dict:
    b = s.generar_banco(TEMA, FUENTES, lambda sistema, usuario: json.dumps(CRUDO))
    assert b is not None and len(b["casos"]) == 2
    return b


def falso(partes, error=None):
    return lambda sistema, usuario: json.dumps({"partes": partes, "error": error})


# ---------- Casos de la prueba docente del 4/12 ----------

PASAJE_ADV = (
    "El adverbio es una categoría invariable: carece de accidentes gramaticales de género y número. "
    "Por eso se dice que los alumnos estaban medio hambrientos y no medios hambrientos."
)
FUENTES_ADV = [{"page": 37, "title": "Adverbio", "text": PASAJE_ADV}]


def adverbio_crudo() -> dict:
    """El ítem del intento #3, con las partes separadas (forma / justificación)."""
    return {
        "pregunta": "En la oración «Los alumnos estaban medios hambrientos», ¿cómo debe escribirse la palabra «medios» y por qué?",
        "reformulacion": "¿Qué cambiarías en «medios hambrientos» y por qué?",
        "idea": "Debe escribirse medio, porque el adverbio es invariable y no cambia de número.",
        "partes": [
            {"texto": "Debe escribirse «medio».", "claves": ["medio"], "pregunta": "¿Cómo quedaría bien escrita esa palabra?"},
            {"texto": "Es invariable: no cambia de número.", "claves": ["invariable", "no cambia", "no varia"],
             "pregunta": "¿Por qué esa palabra no puede ir en plural?"},
        ],
        "errores": [{"texto": "cree que concuerda con hambrientos", "claves": ["concuerda"],
                     "repregunta": "¿Esa palabra cambia de forma según la palabra que acompaña?"}],
        "hueco": "Es un adverbio y no cambia de número: debe escribirse «med___».",
        "pista": "Piensa si esa palabra cambia de forma como los adjetivos.",
        "opciones": [
            "Debe escribirse «medio», porque esa palabra no cambia de número.",
            "Debe escribirse «medios», para ir en plural con «hambrientos».",
            "Debe escribirse «media», porque va con el género de la oración.",
        ],
        "correcta": 0,
        "frase": "El adverbio es una categoría invariable: carece de accidentes gramaticales de género y número.",
    }


def banco_adverbio() -> dict:
    item = s._item(adverbio_crudo(), FUENTES_ADV)
    assert item is not None
    return {"formato": 1, "tema": {"id": "adverbio", "nombre": "Adverbio", "desde": 37, "hasta": 38},
            "casos": [{"principal": item, "comprobacion": item}], "cierre": item}


def prueba_e5_ayuda_visible() -> None:
    """E5: la ayuda de nivel 1 trae el contenido de la pista en el mensaje, no solo el nombre del escalón."""
    b = banco_adverbio()
    _, v, e = s.paso(b, s.nuevo_estado(), "ayuda")
    assert e["rama"] == "ayuda" and v["nivel"] == 1
    texto = v["mensajes"][-1]["texto"]
    assert "Piensa si esa palabra cambia de forma" in texto, texto
    assert texto.startswith("Ayuda 1 de 4"), texto


def prueba_e7_acumula() -> None:
    """E7: «debe decir medio» y luego «porque es invariable» completan la idea entre los dos mensajes."""
    b = banco_adverbio()
    est, v, e = s.paso(b, s.nuevo_estado(), "responder", "debe decir medio", generar_json=falso([True, False]))
    assert e["rama"] == "parcial", e
    est, v, e = s.paso(b, est, "responder", "porque es invariable", generar_json=falso([False, True]))
    assert e["rama"] == "completa" and e["resultado"] == "construida", e
    guardada = est["ideas"][-1]["texto"]
    assert "medio" in guardada and "invariable" in guardada, guardada


def prueba_e9_no_se_con_avance() -> None:
    """E9: «no sé» después de un avance pide lo que falta, no la pregunta entera otra vez."""
    b = banco_adverbio()
    item = b["casos"][0]["principal"]
    est, v, e = s.paso(b, s.nuevo_estado(), "responder", "debe decir medio", generar_json=falso([True, False]))
    est, v, e = s.paso(b, est, "no_se")
    texto = " ".join(m["texto"] for m in v["mensajes"])
    assert item["partes"][1]["pregunta"] in texto, texto
    assert "de otra forma" not in texto and not v["alt"], (texto, v["alt"])
    assert "Ya tienes" in texto, texto
    # Sin avance se mantiene la reformulación.
    _, v, _ = s.paso(b, s.nuevo_estado(), "no_se")
    assert v["alt"]


def prueba_e8_parte_sin_mezcla() -> None:
    """E8: si la pregunta pide corregir y justificar, la forma correcta va sola en su parte."""
    assert s._item(adverbio_crudo(), FUENTES_ADV) is not None
    mezclada = adverbio_crudo()
    mezclada["partes"][0]["texto"] = "Debe escribirse «medio» porque es un adverbio."
    assert s._item(mezclada, FUENTES_ADV) is None
    assert "forma y justificación" in " ".join(s.problemas_item(s._armar(mezclada, FUENTES_ADV)))


def prueba_e6_opcion_completa() -> None:
    """E6: la opción correcta del nivel 2 responde la pregunta entera (toca cada parte)."""
    corta = adverbio_crudo()
    corta["opciones"][0] = "Debe escribirse «medio»."
    assert s._item(corta, FUENTES_ADV) is None
    assert "opción correcta" in " ".join(s.problemas_item(s._armar(corta, FUENTES_ADV)))


def prueba_hueco_no_delata() -> None:
    """TASK-67: la frase para completar no trae la respuesta: el ___ va donde está la respuesta."""
    assert s._item(adverbio_crudo(), FUENTES_ADV) is not None
    for malo in ("Debe escribirse medio porque es ___.", "Debe escribirse «medio» porque es un ___."):
        crudo = adverbio_crudo()
        crudo["hueco"] = malo
        assert "la frase para completar trae la respuesta" in s.problemas_item(s._armar(crudo, FUENTES_ADV)), malo
    sino = {"pregunta": "¿Es «de metal» un adjetivo?", "reformulacion": "",
            "partes": [{"texto": "No es un adjetivo.", "claves": ["adjetiv"]}]}
    assert s.hueco_delata({**sino, "hueco": "No es un adjetivo porque se une con una ___."})
    assert not s.hueco_delata({**sino, "hueco": "«De metal» ___ es un adjetivo, porque se une al sustantivo con una preposición."})


def prueba_revision_pr59() -> None:
    """Revisión del PR #59: claves con tilde, plazo del juicio del ejemplo y «Para repasar» sin lo resuelto."""
    item = {"pregunta": "Según su acento, ¿qué tipo de palabra es «rápido»?", "reformulacion": "",
            "partes": [{"texto": "Es una palabra de ese tipo.", "claves": ["Esdrújula"]}],
            "hueco": "Es una palabra esdrujula porque ___."}
    assert s.hueco_delata(item)  # la clave con tilde y mayúscula se compara normalizada
    assert not s.hueco_delata({**item, "hueco": "Es una palabra ___ porque el acento cae en la antepenúltima sílaba."})
    import time
    lento = lambda sis, usu: (time.sleep(s.PLAZO_CLASIFICAR_S + 1), "{}")[1]
    plazo, s.PLAZO_CLASIFICAR_S = s.PLAZO_CLASIFICAR_S, 0.2
    try:
        inicio = time.monotonic()
        assert s._juzgar_analogia({"pregunta": "p", "idea": "i"}, "un ejemplo", lento) is None
        assert time.monotonic() - inicio < 1.5
    finally:
        s.PLAZO_CLASIFICAR_S = plazo
    estado = {**s.nuevo_estado(), "fase": "fin", "terminado": True, "ideas": [
        {"caso": 0, "fase": "principal", "texto": "a", "estado": "construida", "idea": "I0"},
        {"caso": 1, "fase": "principal", "texto": "b", "estado": "con_material", "idea": "I1"},
        {"caso": 2, "fase": "principal", "texto": "", "estado": "para_repasar", "idea": "I2"},
        {"caso": 2, "fase": "cierre", "texto": "c", "estado": "comprobada", "idea": "I3"}]}
    banco = {"tema": {"nombre": "T"}, "casos": [{}, {}, {}]}
    vista = s.armar_vista(banco, estado, [], None)
    assert [r["texto"] for r in vista["repasar"]] == ["I1", "I2"], vista["repasar"]


def prueba_opciones_como_objetos() -> None:
    """Hallazgo al regenerar: el modelo puede mandar las opciones como objetos con su marca de correcta."""
    crudo = adverbio_crudo()
    crudo["opciones"] = [{"texto": t, "correcta": i == 0} for i, t in enumerate(crudo["opciones"])]
    del crudo["correcta"]
    item = s._item(crudo, FUENTES_ADV)
    assert item and item["opciones"][0].startswith("Debe escribirse «medio»") and item["correcta"] == 0
    roto = {**s._armar(adverbio_crudo(), FUENTES_ADV), "opciones": ["{'texto': 'x'}", "b", "c"]}
    assert "una opción no es texto" in s.problemas_item(roto)


PRUEBAS_DOCENTE = [
    prueba_opciones_como_objetos,
    prueba_hueco_no_delata,
    prueba_revision_pr59,
    prueba_e5_ayuda_visible,
    prueba_e7_acumula,
    prueba_e9_no_se_con_avance,
    prueba_e8_parte_sin_mezcla,
    prueba_e6_opcion_completa,
]


def main() -> None:
    for prueba in PRUEBAS_DOCENTE:
        prueba()
    b = banco()
    item = b["casos"][0]["principal"]
    assert item["pagina"] == 98 and item["frase"] in PASAJE

    # Un ítem cuya pista revela la frase se descarta.
    malo = item_crudo("¿Cuál es el sujeto?", "x" * 20, ["a"])
    malo["pista"] = "Recuerda: " + malo["frase"]
    assert s._item(malo, FUENTES) is None
    # Una frase que no está en el material se reemplaza por la oración más cercana del pasaje.
    inventada = item_crudo("¿Cuál es el sujeto?", "El sujeto concuerda en número y persona con el verbo.", ["a"])
    inventada["frase"] = "Frase que el material no dice en ningún lado."
    arreglado = s._item(inventada, FUENTES)
    assert arreglado and s.normalizar(arreglado["frase"]) in s.normalizar(PASAJE)

    inicio = s.atender({"accion": "iniciar", "tema": TEMA, "banco": b}, archivo=None)
    assert inicio["origen"] == "generado" and inicio["huella"] == s.huella(b)
    # El banco revisado en disco gana sobre el de la base.
    otro = s.atender({"accion": "iniciar", "curso": "c", "tema": TEMA, "banco": b}, archivo=lambda c, t: {**b, "revisado": True})
    assert otro["origen"] == "archivo" and otro["banco"]["revisado"]
    assert s.banco_archivo("../x", "sujeto") is None and s.banco_archivo("c", "../../etc") is None
    # Sin claves del modelo, se derivan del texto esperado.
    sin_claves = item_crudo("¿Cuál es el sujeto?", "Las novelas concuerdan con el verbo.", [])
    assert s._item(sin_claves, FUENTES)["partes"][0]["claves"]
    estado = inicio["estado"]
    assert inicio["vista"]["pregunta"] == item["pregunta"] and inicio["vista"]["ayuda"] is None
    # La misma operación de ayuda no sube dos veces; otra operación sí.
    op1, op2 = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
    una = s.atender({"accion": "ayuda", "tema": TEMA, "banco": b, "estado": estado, "operacion": op1})
    assert una["vista"]["nivel"] == 1 and una["estado"]["operaciones"] == [op1]
    otra = s.atender({"accion": "ayuda", "tema": TEMA, "banco": b, "estado": una["estado"], "operacion": op1})
    assert otra["vista"]["nivel"] == 1 and "evento" not in otra
    tercera = s.atender({"accion": "ayuda", "tema": TEMA, "banco": b, "estado": otra["estado"], "operacion": op2})
    assert tercera["vista"]["nivel"] == 2
    reabierta = s.atender({"accion": "abrir", "tema": TEMA, "banco": b, "estado": tercera["estado"]})
    assert reabierta["vista"]["nivel"] == 2 and reabierta["estado"]["nivel"] == 2
    assert "idea" not in json.dumps(inicio["vista"]) or item["idea"] not in json.dumps(inicio["vista"], ensure_ascii=False)

    # Ramas sin modelo.
    _, v, e = s.paso(b, estado, "responder", "")
    assert e["rama"] == "vacia"
    _, v, e = s.paso(b, estado, "responder", "no sé")
    assert e["rama"] == "no_se" and v["alt"]
    _, v, e = s.paso(b, estado, "responder", "es la palabra o grupo de palabras que concuerda en número y persona")
    assert e["rama"] == "copia"
    # Una explicación propia que reutiliza la terminología del curso no es una copia.
    propia = "Las novelas hacen de sujeto porque concuerdan en número con el verbo encantan, no por el lugar que ocupan."
    assert not s.copia_material(propia, [PASAJE, item["frase"]])
    _, _, e = s.paso(b, estado, "responder", propia)
    assert e["rama"] == "completa" and e["clasificador"] == "palabras"
    # Una clave del error que también está en la respuesta buena no convierte un acierto en error.
    con_ruido = json.loads(json.dumps(item))
    con_ruido["errores"][0]["claves"] = ["novelas", "hermano"]
    assert s.clasificar(con_ruido, "las novelas concuerdan en número")[0] == "completa"
    assert s.clasificar(con_ruido, "las novelas")[0] == "parcial"
    assert s.clasificar(con_ruido, "es el hermano")[0] == "error"

    # Ramas con el clasificador.
    _, v, e = s.paso(b, estado, "responder", "hermano", generar_json=falso([False, False], "e1"))
    assert e["rama"] == "error" and e["clasificador"] == "llm" and "hermano" in v["mensajes"][0]["texto"]
    est, v, e = s.paso(b, estado, "responder", "las novelas", generar_json=falso([True, False]))
    assert e["rama"] == "parcial" and "¿Por qué lo sabes?" in v["mensajes"][0]["texto"]
    # TASK-67: la segunda vez parcial sube a la pista 1; ninguna pista se adelanta.
    est, v, e = s.paso(b, est, "responder", "las novelas", generar_json=falso([True, False]))
    assert v["nivel"] == 1 and "Te doy una pista" in v["mensajes"][0]["texto"] and "___" not in v["mensajes"][0]["texto"]
    _, v, e = s.paso(b, estado, "responder", "algo", generar_json=falso([False, False]))
    assert e["rama"] == "vaga" and v["mensajes"][0]["texto"].startswith("Ajá")
    # Si el modelo falla, se usan las palabras clave.
    def roto(sistema, usuario):
        raise ValueError("caido")
    _, v, e = s.paso(b, estado, "responder", "las novelas porque concuerdan en número", generar_json=roto)
    assert e["clasificador"] == "palabras" and e["rama"] == "completa"

    # Escalera (TASK-61): dos mini explicaciones, completar la frase y la respuesta con analogía.
    # «Pedir ayuda» abre los niveles 3 y 4 sin exigir un intento. Ya no hay opciones ni material completo.
    con_mini = json.loads(json.dumps(b))
    principal = con_mini["casos"][0]["principal"]
    principal["mini"] = ["El sujeto es quien concuerda con el verbo.", "Mira qué palabra cambia si el verbo pasa a singular."]
    est = estado
    est, v, e = s.paso(con_mini, est, "ayuda")
    assert v["nivel"] == 1 and v["ayuda"] == {"nivel": 1, "tipo": "pista", "texto": principal["mini"][0]}
    assert principal["mini"][0] in v["mensajes"][0]["texto"]
    est, v, e = s.paso(con_mini, est, "ayuda")
    assert v["nivel"] == 2 and v["ayuda"]["texto"] == principal["mini"][1] and "opcion" not in v["acciones"]
    _, _, e = s.paso(con_mini, est, "opcion", opcion=1)
    assert e["rama"] == "opcion_fuera"
    # Flujo fijo del «no sé» en el nivel 2: otra forma de preguntar y luego la ayuda 3 de frente.
    est_ns, v, e = s.paso(con_mini, est, "no_se")
    assert e["rama"] == "no_se" and v["nivel"] == 2 and v["alt"]
    est_ns, v, e = s.paso(con_mini, est_ns, "responder", "no tengo la más remota idea")
    assert e["rama"] == "no_se" and v["nivel"] == 3 and v["ayuda"]["tipo"] == "hueco"
    est_ns, v, e = s.paso(con_mini, est_ns, "ayuda")
    assert v["nivel"] == 4 and v["ayuda"]["tipo"] == "respuesta"
    # Desde el inicio, dos «no sé» también llevan directo a la ayuda 3.
    est_ns, v, _ = s.paso(con_mini, s.nuevo_estado(), "no_se")
    est_ns, v, _ = s.paso(con_mini, est_ns, "no_se")
    assert v["nivel"] == 3
    est, v, e = s.paso(con_mini, est, "ayuda")
    assert v["nivel"] == 3 and v["ayuda"] == {"nivel": 3, "tipo": "hueco", "texto": principal["hueco"]}
    est, v, e = s.paso(con_mini, est, "ayuda")
    assert v["nivel"] == 4 and v["ayuda"]["tipo"] == "respuesta" and v["ayuda"]["texto"] == principal["idea"]
    assert "analogía" in v["mensajes"][0]["texto"] and v["acciones"] == ["responder", "saltar"]
    est, v, e = s.paso(con_mini, est, "ayuda")
    assert e["rama"] == "ultimo_recurso"
    # La analogía: repetir la respuesta no vale; una explicación floja pide otra; una buena cierra el ejercicio.
    _, v, e = s.paso(con_mini, est, "responder", principal["idea"])
    assert e["rama"] == "copia"
    juez = lambda veredicto, detalle="": (lambda sis, usu: json.dumps({"veredicto": veredicto, "detalle": detalle}))
    est2, v, e = s.paso(con_mini, est, "responder", "es como algo", generar_json=juez("no", "¿Quién concuerda en tu ejemplo?"))
    texto = v["mensajes"][0]["texto"]
    assert e["rama"] == "analogia_floja" and "¿Quién concuerda en tu ejemplo?" in texto and not est2["listo"]
    assert "salta" not in texto  # la salida se ofrece desde el segundo intento flojo
    _, v, _ = s.paso(con_mini, est2, "responder", "es como otra cosa", generar_json=juez("no", "Piensa en el verbo.."))
    assert ".." not in v["mensajes"][0]["texto"] and "salta" in v["mensajes"][0]["texto"]
    analogia = "Es como un equipo: el capitán y la camiseta van juntos, si son varios jugadores cambian todas las camisetas."
    est, v, e = s.paso(con_mini, est2, "responder", analogia, generar_json=juez("entendio"))
    assert e["rama"] == "analogia_ok" and e["resultado"] == "con_material" and v["acciones"] == ["siguiente", "parecido"]
    assert v["mensajes"][0]["texto"].startswith(s.FELICIDADES)
    # Si se acerca, se valida igual y se suma el matiz que faltó.
    _, v, e = s.paso(con_mini, est2, "responder", analogia, generar_json=juez("cerca", "si mezclas géneros, gana el masculino"))
    assert e["rama"] == "analogia_cerca" and e["resultado"] == "con_material"
    assert "Un detalle más: si mezclas géneros, gana el masculino." in v["mensajes"][0]["texto"]
    # Sin modelo, una explicación propia de seis palabras o más se acepta.
    _, _, e = s.paso(con_mini, est2, "responder", analogia, generar_json=None)
    assert e["rama"] == "analogia_ok"
    # Bancos sin «mini»: la pista y la pregunta de la primera parte.
    _, v, _ = s.paso(b, estado, "ayuda")
    assert v["ayuda"]["texto"] == item["pista"]

    # Saltar: queda para repasar y pasa al caso siguiente, también desde el caso de comprobación.
    est, v, e = s.paso(b, estado, "saltar")
    assert e["rama"] == "saltar" and e["resultado"] == "para_repasar"
    assert est["caso"] == 1 and est["fase"] == "principal" and est["ideas"][-1]["estado"] == "para_repasar"
    # Variante 1: cada caso empieza por su comprobación; una práctica nueva no repite la pregunta.
    otra_vez = s.atender({"accion": "iniciar", "tema": TEMA, "banco": b, "variante": 1}, archivo=None)
    assert otra_vez["vista"]["pregunta"] == b["casos"][0]["comprobacion"]["pregunta"] != item["pregunta"]

    # Recorrido completo sin ayuda: construida → comprobada en el caso nuevo.
    est = estado
    est, v, e = s.paso(b, est, "responder", "las novelas, concuerda", generar_json=falso([True, True]))
    assert e["resultado"] == "construida" and v["mensajes"][0]["texto"].startswith(s.FELICIDADES)
    assert v["acciones"] == ["siguiente", "parecido"]
    # TASK-67: el caso parecido es opcional. «Siguiente ejercicio» pasa al caso 2.
    salto, v2, _ = s.paso(b, est, "siguiente")
    assert salto["caso"] == 1 and v2["fase"] == "principal"
    est, v, e = s.paso(b, est, "parecido")
    assert v["fase"] == "comprobacion" and v["niveles"] == [1, 2, 3, 4]
    est, v, e = s.paso(b, est, "ayuda")
    assert v["nivel"] == 1
    est, v, e = s.paso(b, est, "responder", "tu silencio, concuerda", generar_json=falso([True, True]))
    assert e["resultado"] == "comprobada" and "ayuda 1" in v["mensajes"][0]["texto"] and v["acciones"] == ["siguiente"]
    quieto, _, e = s.paso(b, est, "parecido")  # desde la comprobación no hay otro parecido
    assert e["rama"] == "parecido" and quieto["fase"] == "comprobacion" and quieto["caso"] == est["caso"]
    for _ in range(3):
        est, v, e = s.paso(b, est, "siguiente")
        if v["fase"] == "cierre":
            break
        est, v, e = s.paso(b, est, "responder", "ok concuerda", generar_json=falso([True, True]))
    assert v["fase"] == "cierre" and v["niveles"] == [] and v["ayuda"] is None
    est, v, e = s.paso(b, est, "responder", "cambio el verbo", generar_json=falso([True, False]))
    assert e["resultado"] is None and v["mensajes"][0]["tipo"] == "sigue"
    est, v, e = s.paso(b, est, "responder", "cambio el verbo", generar_json=falso([True, False]))
    assert e["resultado"] == "para_repasar"
    est, v, e = s.paso(b, est, "siguiente")
    assert v["fase"] == "fin" and est["terminado"] and v["acciones"] == []

    # Invariante: en 1.000 recorridos al azar nada revela la idea ni la frase antes del nivel 3.
    rng = random.Random(7)
    acciones = ["responder", "ayuda", "no_se", "opcion", "siguiente", "parecido", "repasar", "saltar"]
    for _ in range(1000):
        est = s.nuevo_estado()
        for _ in range(rng.randint(1, 25)):
            accion = rng.choice(acciones)
            partes = [rng.random() < 0.4, rng.random() < 0.4]
            error = "e1" if rng.random() < 0.2 else None
            texto = rng.choice(["", "no sé", "las novelas", "algo raro", "hermano"])
            est, v, e = s.paso(b, est, accion, texto, rng.randint(0, 2), falso(partes, error))
            assert not e["revelo"], (accion, e)
            if v["fase"] != "fin" and v["nivel"] < 3 and not est["reescribir"] and not est["listo"]:
                visible = json.dumps({k: v[k] for k in ("pregunta", "alt", "mensajes")}, ensure_ascii=False)
                actual = s.item_actual(b, est)
                assert actual["frase"] not in visible and actual["idea"] not in visible
            if est["terminado"]:
                break

    # Sin banco ni material: aviso claro, sin excepción.
    vacio = s.atender({"accion": "iniciar", "tema": TEMA}, lambda a, b: "{}", lambda d, h: [], archivo=None)
    assert vacio == {"ok": False, "error": "sin_material"}

    # Diccionario de Lenguaje y estrés sobre los bancos del curso, sin modelo.
    diccionario_y_estres()
    print("comprobar_socratico: ok")


# Respuestas como las escribiría un alumno que sabe el tema, y la confusión típica.
# (caso del banco, respuesta buena, error típico). En acentuación se usa el caso 1: el error
# frecuente del caso 0 solo repite claves de la respuesta buena y no se distingue sin modelo.
DICCIONARIO = {
    "sujeto": (
        0,
        "El sujeto es buenos amigos y su núcleo es amigos, porque concuerda con el verbo visitan.",
        "El sujeto es los fines de semana porque está al final de la oración.",
    ),
    "acentuacion": (
        1,
        "Debe escribirse maíz. Es un hiato acentual formado por la vocal abierta a, que es átona, "
        "y la vocal cerrada i, que es tónica; por eso siempre lleva tilde.",
        "No lleva tilde porque maiz es aguda y termina en z.",
    ),
    "coma": (
        0,
        "María Alejandra, prepárate para la llegada de tu padre. Se coloca coma porque María Alejandra funciona como vocativo.",
        "No lleva coma porque es el sujeto de la oración.",
    ),
    "verbo": (
        0,
        "El lexema es trabaj- y el morfema es -ó. Se obtiene al eliminar la terminación del infinitivo trabajar.",
        "El lexema es trabajó completo y no tiene morfema porque es una sola palabra.",
    ),
}


def _items(banco: dict):
    for caso in banco["casos"]:
        yield caso["principal"]
        yield caso["comprobacion"]
    yield banco["cierre"]


def diccionario_y_estres() -> None:
    raiz = Path(__file__).resolve().parent.parent / "practicas" / "nivelacion-lenguaje"
    bancos = [(p.stem, json.loads(p.read_text(encoding="utf-8"))) for p in sorted(raiz.glob("*.json"))]
    assert len(bancos) >= 20

    for tema, banco in bancos:
        for item in _items(banco):
            junto = " ".join(p["texto"] for p in item["partes"])
            rama = s.clasificar(item, junto)[0]
            if rama == "copia":
                claves = " ".join(" ".join(p["claves"]) for p in item["partes"])
                assert s.clasificar(item, claves)[0] == "completa", (tema, claves)
            else:
                assert rama == "completa", (tema, rama, junto[:80])
            primera = item["partes"][0]["texto"]
            if s.clasificar(item, primera)[0] != "copia":
                assert s.clasificar(item, primera)[0] != "error", (tema, primera[:80])

        # El alumno que sabe termina el tema sin pedir ayuda.
        est = s.nuevo_estado()
        for _ in range(40):
            if est["terminado"]:
                break
            item = s.item_actual(banco, est)
            texto = " ".join(p["texto"] for p in item["partes"])
            if s.copia_material(texto, [item["frase"], item["pasaje"]]):
                texto = " ".join(" ".join(p["claves"]) for p in item["partes"])
            est, _, e = s.paso(banco, est, "responder", texto)
            assert e["resultado"] in ("construida", "comprobada", "con_material", "para_repasar"), (tema, e["rama"], e["resultado"])
            est, _, _ = s.paso(banco, est, "siguiente")
        assert est["terminado"], tema

    for tema, (caso, bien, mal) in DICCIONARIO.items():
        banco = next(b for nombre, b in bancos if nombre == tema)
        item = banco["casos"][caso]["principal"]
        assert s.clasificar(item, bien)[0] == "completa", (tema, bien)
        assert s.clasificar(item, mal)[0] == "error", (tema, mal)
        est, _, e = s.paso(banco, {**s.nuevo_estado(), "caso": caso}, "responder", bien)
        assert e["resultado"] == "construida", (tema, e)

    rng = random.Random(4)
    acciones = ["responder", "ayuda", "no_se", "opcion", "siguiente", "parecido", "repasar", "saltar"]
    textos = ["", "no sé", "mmm", "asdf", "la " * 80, "no entiendo", "sí", "¿?"]
    for tema, banco in bancos:
        est = s.nuevo_estado()
        for _ in range(80):
            accion = rng.choice(acciones)
            est, v, e = s.paso(banco, est, accion, rng.choice(textos), rng.choice([None, -1, 0, 1, 2, 9, "x"]))
            assert not e["revelo"], (tema, accion, e["rama"])
            if v["fase"] != "fin" and v["nivel"] < 3 and not est["reescribir"] and not est["listo"]:
                visible = json.dumps({k: v[k] for k in ("pregunta", "alt", "mensajes")}, ensure_ascii=False)
                actual = s.item_actual(banco, est)
                assert actual["frase"] not in visible and actual["idea"] not in visible
            if est["terminado"]:
                est = s.nuevo_estado()


if __name__ == "__main__":
    main()
