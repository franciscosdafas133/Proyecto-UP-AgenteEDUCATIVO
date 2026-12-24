#!/usr/bin/env python3
"""Qué cierra un ejercicio de la práctica y qué no. Sin red: el juez es un guion.

El modelo da el veredicto y las partes; el código decide. Aquí se comprueba el código: qué hace con cada
veredicto, qué pasa si no llega y que una práctica empezada antes del cambio se puede terminar.
"""

import copy
import itertools
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import error_proveedor
import esquemas
import socratico as s

TODAVIA = "todavía no"
VEREDICTOS = ("correcta", "incompleta", "incorrecta", "no_evaluable")
BANCOS = {r.stem: json.loads(r.read_text(encoding="utf-8")) for r in sorted((s.BANCOS / "nivelacion-lenguaje").glob("*.json"))}


def juez(partes, veredicto, error=None):
    return lambda sistema, usuario: json.dumps({"partes": partes, "veredicto": veredicto, "error": error})


def responde(banco, texto, modelo, estado=None):
    estado, vista, evento = s.paso(banco, estado or s.nuevo_estado(), "responder", texto, generar_json=modelo)
    return estado, " ".join(m["texto"] for m in vista["mensajes"]), evento


def en(tema, caso=0, fase="principal"):
    """(banco, estado, ítem) en ese ejercicio."""
    estado = {**s.nuevo_estado(), "caso": caso, "fase": fase}
    return BANCOS[tema], estado, s.item_actual(BANCOS[tema], estado)


def ejercicios():
    for tema, banco in BANCOS.items():
        for caso, fase in itertools.product(range(len(banco["casos"])), ("principal", "comprobacion")):
            yield (f"{tema} {caso + 1} {fase}", *en(tema, caso, fase))
        yield (f"{tema} cierre", *en(tema, 0, "cierre"))


def sin_tipo(banco):
    viejo = copy.deepcopy(banco)
    for item in [*(i for c in viejo["casos"] for i in c.values()), viejo["cierre"]]:
        for parte in item["partes"]:
            del parte["tipo"]
    return viejo


def prueba_cada_parte_tiene_tipo():
    assert len(BANCOS) == 22
    for donde, _, _, item in ejercicios():
        tipos = [p.get("tipo") for p in item["partes"]]
        assert set(tipos) <= {"respuesta", "porque"} and "respuesta" in tipos, (donde, tipos)


def prueba_la_respuesta_sin_porque_cierra():
    """«y murió», «que contiene» y también elegir entre dos opciones: se cierra y EDÜKA pone el porqué."""
    for (tema, caso), texto in {("verboides", 0): "y murió", ("verboides", 1): "que contiene", ("adjetivo", 1): "no"}.items():
        banco, estado, item = en(tema, caso)
        for veredicto in ("correcta", "incompleta"):  # al faltar el porqué, el modelo puede decir cualquiera de los dos
            final, dicho, evento = responde(banco, texto, juez([True, False], veredicto), estado)
            assert evento["rama"] == "completa" and evento["resultado"] == "construida" and final["listo"], (texto, evento)
            assert dicho.startswith("Correcto") and item["idea"] in dicho, dicho


def prueba_la_oracion_bien_escrita_no_es_copia():
    """La oración corregida puede estar en el material: escribirla entera también es acertar."""
    banco, estado, item = en("verboides", 1)
    entera = "Ana ha encontrado un cofre que contiene antiguas fotografías"
    assert s.copia_material(entera, [item["frase"], item["pasaje"]])
    assert responde(banco, entera, juez([True, False], "correcta"), estado)[2]["rama"] == "completa"


def prueba_una_parte():
    """Falta una parte: «Vas bien, falta…» y solo eso. El porqué suelto también es un avance, no un error."""
    banco, estado, item = en("sujeto")
    estado, dicho, evento = responde(banco, "buenos amigos", juez([True, False], "incompleta"), estado)
    assert evento["rama"] == "parcial" and dicho.startswith("Vas bien, falta") and item["partes"][1]["pregunta"] in dicho
    assert item["partes"][0]["pregunta"] not in dicho
    assert responde(banco, "amigos", juez([False, True], "correcta"), estado)[2]["rama"] == "completa"
    banco, estado, item = en("verboides")
    _, dicho, evento = responde(banco, "gerundio de posterioridad", juez([False, True], "incompleta"), estado)
    assert evento["rama"] == "parcial" and dicho.startswith("Vas bien, falta") and item["partes"][0]["pregunta"] in dicho


def prueba_lo_equivocado_no_cierra():
    for tema, texto in (("verboides", "muriendo"), ("articulo", "la aula"), ("acentuacion", "se debe escribir caracter, sin tilde")):
        banco, estado, item = en(tema)
        for error in (None, "e1"):
            final, dicho, evento = responde(banco, texto, juez([False] * len(item["partes"]), "incorrecta", error), estado)
            assert evento["rama"] == "error" and not final["listo"] and dicho.lower().startswith(TODAVIA), (texto, dicho)
            # Con el error conocido, primero su repregunta; si no, la ayuda que toca.
            assert final["nivel"] == (0 if error else 1), (texto, final["nivel"])


def prueba_el_error_frecuente_nunca_cierra():
    """Marque lo que marque el modelo en las partes, con el error frecuente o el veredicto «incorrecta» no se cierra."""
    for donde, banco, estado, item in ejercicios():
        for partes in itertools.product([True, False], repeat=len(item["partes"])):
            for veredicto, error in [*((v, item["errores"][0]["id"]) for v in VEREDICTOS), ("incorrecta", None)]:
                final, _, evento = responde(banco, item["errores"][0]["texto"], juez(list(partes), veredicto, error), estado)
                assert not final["listo"] and evento["rama"] != "completa", (donde, partes, veredicto)


def prueba_todavia_no_solo_con_incorrecta():
    for donde, banco, estado, item in ejercicios():
        for partes in itertools.product([True, False], repeat=len(item["partes"])):
            for veredicto in VEREDICTOS:
                _, dicho, _ = responde(banco, "una respuesta", juez(list(partes), veredicto), estado)
                assert "Ajá" not in dicho
                cumple = not s._faltan(item, list(partes), estado["fase"] == "cierre")
                assert (TODAVIA in dicho.lower()) == (veredicto == "incorrecta" and not cumple), (donde, veredicto, dicho)


def prueba_una_incorrecta_no_deja_resuelto_el_ejercicio():
    """Lo logrado en varios mensajes se suma, pero una respuesta incorrecta no completa lo que faltaba."""
    banco, estado, _ = en("sujeto")
    estado, _, _ = responde(banco, "buenos amigos", juez([True, False], "incompleta"), estado)
    estado, _, evento = responde(banco, "los fines de semana, núcleo amigos", juez([False, True], "incorrecta"), estado)
    assert evento["rama"] == "error"
    assert responde(banco, "algo", juez([False, False], "incompleta"), estado)[2]["rama"] == "parcial"


def prueba_en_el_cierre_cuenta_todo():
    banco, estado, _ = en("adverbio", fase="cierre")
    marcado = copy.deepcopy(banco)
    marcado["cierre"]["partes"][0]["tipo"] = "porque"  # la regla: en el cierre el porqué también cuenta
    final, dicho, _ = responde(marcado, "están muy contentas", juez([False, True], "incompleta"), estado)
    assert not final["listo"] and marcado["cierre"]["partes"][0]["pregunta"] in dicho
    assert responde(marcado, "es invariable: están muy contentas", juez([True, True], "correcta"), estado)[0]["listo"]


def lento(sistema, usuario):
    time.sleep(0.6)
    return json.dumps({"partes": [True, True], "veredicto": "correcta", "error": None})


def caido(sistema, usuario):
    raise error_proveedor.ErrorProveedor("caído")


def cortado(sistema, usuario):
    raise SystemExit("sin clave")


def prueba_sin_modelo_no_se_califica():
    """Apagado, caído, lento o con una salida inválida: ni cierra, ni cuenta el intento, ni dice que está mal."""
    invalida = json.dumps({"partes": [True, True], "error": None})  # sin veredicto
    plazo, s.PLAZO_CLASIFICAR_S = s.PLAZO_CLASIFICAR_S, 0.2
    try:
        modelos = {"apagado": None, "caído": caido, "sin clave": cortado, "fuera de plazo": lento,
                   "salida inválida": lambda a, b: invalida, "prosa": lambda a, b: "Correcta."}
        for nombre, modelo in modelos.items():
            for tema, texto in (("verboides", "y murió, porque el gerundio no expresa una acción posterior al verbo principal"),
                                ("acentuacion", "se debe escribir caracter, sin tilde")):
                for fase in ("principal", "cierre"):
                    banco, estado, _ = en(tema, fase=fase)
                    final, dicho, evento = responde(banco, texto, modelo, estado)
                    assert dicho == s.SIN_REVISAR, (nombre, dicho)
                    assert final == estado, (nombre, "cambió el estado")
                    assert (evento["rama"], evento["resultado"], evento["clasificador"]) == ("no_evaluable", None, None), evento
            # Al explicar con una analogía, igual: antes bastaba con escribir seis palabras.
            banco, estado, _ = en("verboides")
            estado = {**estado, "nivel": 4, "reescribir": True}
            final, dicho, evento = responde(banco, "no se que poner aqui la verdad", modelo, estado)
            assert dicho == s.SIN_REVISAR and final == estado and evento["rama"] == "no_evaluable", (nombre, dicho)
    finally:
        s.PLAZO_CLASIFICAR_S = plazo


def prueba_no_evaluable_del_modelo():
    banco, estado, _ = en("verboides")
    for salida in (([False, False], "no_evaluable"), ([False, False], "correcta"), ([True, False], "incorrecta"),
                   ([True, True], "correcta", "e1")):
        final, dicho, evento = responde(banco, "asdf", juez(*salida), estado)
        assert dicho == s.SIN_REVISAR and final == estado, (salida, dicho)
        assert evento["rama"] == "no_evaluable" and evento["clasificador"] == "llm"


def prueba_practica_empezada_antes():
    """El banco guardado no trae tipos: cuentan todas las partes, como cuando se empezó, y se puede terminar."""
    banco = sin_tipo(BANCOS["verboides"])
    estado, _, evento = responde(banco, "y murió", juez([True, False], "incompleta"))
    assert evento["rama"] == "parcial"
    # A media pregunta, con lo que ya había logrado guardado en la base.
    estado = json.loads(json.dumps(estado))
    estado, _, evento = responde(banco, "gerundio de posterioridad", juez([False, True], "correcta"), estado)
    assert evento["rama"] == "completa"
    for _ in range(20):
        if estado["terminado"]:
            break
        estado, _, _ = s.paso(banco, estado, "siguiente")
        if not estado["terminado"]:
            total = len(s.item_actual(banco, estado)["partes"])
            estado, _, evento = responde(banco, "todo", juez([True] * total, "correcta"), estado)
            assert evento["resultado"] in ("construida", "comprobada"), evento
    assert estado["terminado"]


def prueba_banco_generado_lleva_tipo():
    item = copy.deepcopy(BANCOS["verboides"]["casos"][0]["principal"])
    fuentes = [{"page": 1, "title": "", "text": item["frase"]}]
    assert [p["tipo"] for p in s._armar(item, fuentes)["partes"]] == ["respuesta", "porque"]


def prueba_el_modelo_recibe_el_tipo_y_la_vista_no():
    pedidos = []

    def modelo(sistema, usuario, esquema=None):
        pedidos.append((usuario, esquema))
        return juez([False, True], "incompleta")(sistema, usuario)

    banco, estado, item = en("verboides")
    _, vista, _ = s.paso(banco, estado, "responder", "por la posterioridad", generar_json=modelo)
    usuario, (_, esquema) = pedidos[0]
    assert "1. [respuesta]" in usuario and "2. [porqué]" in usuario
    assert esquema["properties"]["veredicto"]["enum"] == list(VEREDICTOS)
    assert "veredicto" in esquemas.para_openai(esquema)["required"]
    crudo = json.dumps(vista, ensure_ascii=False)
    for clave in ('"partes"', '"claves"', '"idea"', '"porque"', '"respuesta"', '"veredicto"', item["idea"], item["partes"][0]["texto"]):
        assert clave not in crudo, clave


def main():
    pruebas = [f for nombre, f in globals().items() if nombre.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print(f"✓ {prueba.__name__[7:].replace('_', ' ')}")
    print(f"comprobar_practica_cierre: ok ({len(pruebas)} pruebas)")


if __name__ == "__main__":
    main()
