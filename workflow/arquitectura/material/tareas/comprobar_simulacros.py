#!/usr/bin/env python3
"""Simulacros, sin red y con un banco inventado: cada uno trae todo lo que entra en su evaluación y nada más."""

import random
import sys
from pathlib import Path

MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

import calendario_curso as cc  # noqa: E402
import ejercicios as e  # noqa: E402
import quiz_practico as q  # noqa: E402

VECES = 20
# Temas nuevos de cada evaluación, escritos aparte del código para contrastarlo. Los anteriores también entran.
NUEVOS = {
    "practica-1": {"estructura", "acentuacion", "letras", "sustantivo", "adjetivo", "articulo", "adverbio"},
    "parcial": {"pronombres", "verbo"},
    "practica-2": {"verboides", "nexos", "coma", "punto-y-coma", "oracion"},
    "practica-3": {"sujeto", "objetos", "circunstancial", "predicativos"},
    "final": {"voz-pasiva"},
}
SUBJETIVO, OBJETIVO = "predicativos:predicativo subjetivo", "predicativos:predicativo objetivo"


def pregunta(tema: str, n: int, usa: list[str] | None = None, formato: str | None = None) -> dict:
    formato = formato or ("texto" if "texto" in e.FORMATOS[tema] else "eleccion")
    crudo = {"formato": formato, "enunciado": f"Pregunta {n} de {tema}, {formato}, {usa}.", "texto": "Ana lee libros",
             "usa": usa}
    if formato == "sintaxis":
        crudo["soluciones"] = [{"limite": "1 S/P", "0": "N", "1": "N"}]
    elif formato != "redaccion":
        crudo |= {"campos": [{"etiqueta": "Respuesta", "opciones": ["a", "b"]}], "soluciones": [{"0": "a"}]}
    item = e.preparar(crudo, tema)
    assert item, crudo
    return item


BANCO = {tema: [pregunta(tema, n) for n in range(20)] for tema in e.TEMAS}
for _tema, _formatos in e.FORMATOS.items():
    BANCO[_tema] += [pregunta(_tema, n, formato=f) for f in ("redaccion", "sintaxis") if f in _formatos for n in range(20)]
# Ofrece lo que no entra: temas posteriores mezclados con uno visto, y subtemas que no existen.
BANCO["adjetivo"] += [pregunta("adjetivo", n, ["adjetivo", "voz-pasiva"]) for n in range(20)]
BANCO["adverbio"] += [pregunta("adverbio", n, ["adverbio:otro"]) for n in range(20)]


def temas_de(evaluacion: str) -> set[str]:
    ids = list(NUEVOS)
    return set().union(*(NUEVOS[i] for i in ids[:ids.index(evaluacion) + 1]))


def items(armado: dict) -> list[dict]:
    return [i for s in armado["secciones"] for i in s["items"]]


def prueba_calendario_y_secciones() -> None:
    assert [ev["id"] for ev in cc.CALENDARIO["evaluaciones"]] == list(NUEVOS)
    for evaluacion in NUEVOS:
        plan = q.planificar(evaluacion, [])
        repartidos = [tema for s in plan for tema in s["temas"]]
        assert sorted(repartidos) == sorted(temas_de(evaluacion)), f"{evaluacion}: las secciones no cubren el calendario"
        assert sum(s["puntos"] for s in plan) == 20 and len(plan) <= 8, evaluacion
        assert all(s["cantidad"] >= len(s["temas"]) >= 1 for s in plan), f"{evaluacion}: hay temas que no caben en su sección"


def prueba_armar() -> None:
    for evaluacion in NUEVOS:
        # Sin la marca del banco, un tema visto a medias no sale: el predicativo en la Práctica 3.
        espera = temas_de(evaluacion) - ({"predicativos"} if evaluacion == "practica-3" else set())
        anteriores: list[str] = []
        for _ in range(VECES):
            armado = q.armar(evaluacion, [], anteriores, banco=BANCO.get)
            assert armado["ok"] and "aviso" not in armado, (evaluacion, armado)
            salen = items(armado)
            assert sum(s["puntos"] for s in armado["secciones"]) == 20
            assert len({i["id"] for i in salen}) == 20
            usados = {uso for i in salen for uso in e.usos(i)}
            assert usados == espera, (evaluacion, usados ^ espera)
            assert not {i["formato"] for i in salen} & {"redaccion", "sintaxis"}, evaluacion
            assert not {i["id"] for i in salen} & set(anteriores), f"{evaluacion}: repite el intento anterior"
            anteriores = [i["id"] for i in salen]


def prueba_solo_lo_que_no_entra() -> None:
    for evaluacion in NUEVOS:
        ajeno = {tema: lista for tema, lista in BANCO.items() if tema not in temas_de(evaluacion)}
        assert not q.armar(evaluacion, [], [], banco=lambda tema: ajeno.get(tema, []))["ok"], evaluacion


def prueba_marca_del_banco() -> None:
    marcado = BANCO | {
        "predicativos": [pregunta("predicativos", n, [usa]) for usa in (SUBJETIVO, OBJETIVO) for n in range(20)],
        "sujeto": [], "objetos": [],
        "repaso": [pregunta("repaso", n, usa) for usa in (["sujeto", "objetos"], ["sujeto", "voz-pasiva"], ["correo"])
                   for n in range(20)],
    }
    usan = {ev: {u for _ in range(VECES) for i in items(q.armar(ev, [], [], banco=marcado.get)) for u in i.get("usa", [])}
            for ev in NUEVOS}
    assert usan["practica-2"] == set()
    assert usan["practica-3"] == {SUBJETIVO, "sujeto", "objetos"}
    assert usan["final"] == {SUBJETIVO, OBJETIVO, "sujeto", "objetos", "voz-pasiva", "adjetivo"}
    crudo = {"formato": "texto", "enunciado": "Escribe.", "campos": [{"etiqueta": "R"}], "soluciones": [{"0": "a"}]}
    assert e.preparar(crudo, "verbo") and not e.preparar(crudo | {"usa": "verbo"}, "verbo")


def prueba_pedido_en_el_chat() -> None:
    original, q.armar = q.armar, lambda modo, temas, *_: (modo, temas)
    try:
        for n in "123":
            for pedido in (f"PC{n}", f"Para mi práctica calificada número {n}", f"Simulacro de la Práctica {n}"):
                assert q.servicio({"accion": "armar", "modo": "temas", "temas": [], "pedido": pedido})[0] == f"practica-{n}"
                assert set(e.opciones_tema(pedido)) == temas_de(f"practica-{n}"), pedido
        assert q.servicio({"accion": "armar", "modo": "temas", "temas": ["coma"], "pedido": "PC1"}) == ("temas", ["coma"])
        assert q.servicio({"accion": "armar", "modo": "temas", "pedido": "quiz de la coma"}) == ("temas", ["coma"])
    finally:
        q.armar = original


def main() -> None:
    random.seed(20270104)
    prueba_calendario_y_secciones()
    prueba_armar()
    prueba_solo_lo_que_no_entra()
    prueba_marca_del_banco()
    prueba_pedido_en_el_chat()
    print("simulacros ok")


if __name__ == "__main__":
    main()
