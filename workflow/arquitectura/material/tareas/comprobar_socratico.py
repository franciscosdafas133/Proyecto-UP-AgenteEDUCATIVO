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
        "opciones": ["El sujeto concuerda con el verbo.", "El sujeto es quien siente.", "El sujeto va siempre primero."],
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


def main() -> None:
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
    est, v, e = s.paso(b, est, "responder", "las novelas", generar_json=falso([True, False]))
    assert "___" in v["mensajes"][0]["texto"]
    _, v, e = s.paso(b, estado, "responder", "algo", generar_json=falso([False, False]))
    assert e["rama"] == "vaga" and v["mensajes"][0]["texto"].startswith("Ajá")
    # Si el modelo falla, se usan las palabras clave.
    def roto(sistema, usuario):
        raise ValueError("caido")
    _, v, e = s.paso(b, estado, "responder", "las novelas porque concuerdan en número", generar_json=roto)
    assert e["clasificador"] == "palabras" and e["rama"] == "completa"

    # Escalera: niveles 3-4 bloqueados sin intento.
    est = estado
    est, v, e = s.paso(b, est, "ayuda")
    assert v["nivel"] == 1 and v["ayuda"]["tipo"] == "pista"
    est, v, e = s.paso(b, est, "ayuda")
    assert v["nivel"] == 2 and v["ayuda"]["tipo"] == "opciones" and "correcta" not in v["ayuda"]
    est, v, e = s.paso(b, est, "ayuda")
    assert e["rama"] == "ayuda_bloqueada" and v["nivel"] == 2
    est, v, e = s.paso(b, est, "opcion", opcion=1)
    assert e["rama"] == "opcion_incorrecta" and v["nivel"] == 2  # sigue bloqueado sin intento
    est, v, e = s.paso(b, est, "responder", "no estoy seguro, quizás algo", generar_json=falso([False, False]))
    est, v, e = s.paso(b, est, "ayuda")
    assert v["nivel"] == 3 and v["ayuda"]["texto"] == item["frase"]
    est, v, e = s.paso(b, est, "ayuda")
    assert v["nivel"] == 4 and v["ayuda"]["tipo"] == "material"
    est, v, e = s.paso(b, est, "ayuda")
    assert e["rama"] == "ultimo_recurso" and v["ayuda"]["tipo"] == "idea" and "repasar" in v["acciones"]
    # Con el material a la vista no cuenta como comprobada.
    est, v, e = s.paso(b, est, "responder", "las novelas, concuerda", generar_json=falso([True, True]))
    assert e["resultado"] == "con_material" and v["acciones"] == ["siguiente"]

    # Recorrido completo sin ayuda: construida → comprobada en el caso nuevo.
    est = estado
    est, v, e = s.paso(b, est, "responder", "las novelas, concuerda", generar_json=falso([True, True]))
    assert e["resultado"] == "construida"
    est, v, e = s.paso(b, est, "siguiente")
    assert v["fase"] == "comprobacion" and v["niveles"] == [1, 4]
    est, v, e = s.paso(b, est, "ayuda")
    assert v["nivel"] == 1
    est, v, e = s.paso(b, est, "responder", "tu silencio, concuerda", generar_json=falso([True, True]))
    assert e["resultado"] == "comprobada" and "nivel 1" in v["mensajes"][0]["texto"]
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
    acciones = ["responder", "ayuda", "no_se", "opcion", "siguiente", "repasar"]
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
DICCIONARIO = {
    "sujeto": (
        "El sujeto es fumar en lugares públicos. El núcleo es fumar y funciona como sintagma infinitivo.",
        "El sujeto es varios países porque está al final de la oración.",
    ),
    "acentuacion": (
        "Se escribe césped. Es grave, la penúltima sílaba es la acentuada, y lleva tilde porque termina en consonante distinta de n o s.",
        "Es aguda porque termina en consonante, así que no lleva tilde.",
    ),
    "coma": (
        "María Alejandra, prepárate para la llegada de tu padre. Se usa la coma de vocativo.",
        "No se pone coma porque María Alejandra es el sujeto que realiza la acción.",
    ),
    "verbo": (
        "El verbo correcto es compró, con tilde. Su lexema es compr. Se obtiene al eliminar la terminación del infinitivo comprar.",
        "El lexema es compro completo, sin quitar la terminación.",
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

    for tema, (bien, mal) in DICCIONARIO.items():
        banco = next(b for nombre, b in bancos if nombre == tema)
        item = banco["casos"][0]["principal"]
        assert s.clasificar(item, bien)[0] == "completa", (tema, bien)
        assert s.clasificar(item, mal)[0] == "error", (tema, mal)
        est, _, e = s.paso(banco, s.nuevo_estado(), "responder", bien)
        assert e["resultado"] == "construida", (tema, e)

    rng = random.Random(4)
    acciones = ["responder", "ayuda", "no_se", "opcion", "siguiente", "repasar"]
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
