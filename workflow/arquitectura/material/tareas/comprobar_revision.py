#!/usr/bin/env python3
"""Revisión de textos sin red: el verificador descarta las alucinaciones del 4/12 y la redacción solo ve lo verificado."""

import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config as _config_flujo  # noqa: E402
_config_flujo.FLUJO = "main"  # Prueba el camino de main; el flujo nuevo está en comprobar_flujo_nuevo.py.

import calendario_curso
import responder_pluma as rp
import revision as r

# Lo visto depende del calendario: la prueba no puede cambiar según el día en que se corre.
calendario_curso.hoy = lambda: date(2027, 2, 13)

EVAL = Path(__file__).resolve().parent.parent / "extraido" / "eval"
PARRAFO = (EVAL / "parrafo-real-01.txt").read_text(encoding="utf-8").strip()
SIN_TILDES = (EVAL / "parrafo-real-01-sin-tildes.txt").read_text(encoding="utf-8").strip()

# Lo que el modelo dijo el 4/12 (PDF) y en la línea base del 4/12 (guiones/base-G1-H-S.json).
ALUCINACIONES = [
    {"tipo": "tilde", "fragmento": "tecnologia", "correccion": "tecnología", "regla": "hiato"},  # ya la tiene
    {"tipo": "tilde", "fragmento": "pero", "correccion": "peró", "regla": "aguda"},
    {"tipo": "tilde", "fragmento": "sufra", "correccion": "sufran", "regla": "concordancia"},
    {"tipo": "tilde", "fragmento": "benefician", "correccion": "beneficiando", "regla": "gerundio"},
    {"tipo": "tilde", "fragmento": "experimentacion", "correccion": "experimentación", "regla": "aguda"},
    {"tipo": "tilde", "fragmento": "tambien", "correccion": "también", "regla": "aguda"},
    {"tipo": "tilde", "fragmento": "semiautomatico", "correccion": "semiautomático", "regla": "esdrújula"},
    {"tipo": "tilde", "fragmento": "número", "correccion": "numero", "regla": "llana"},
    {"tipo": "tilde", "fragmento": "trae", "correccion": "traé", "regla": "aguda"},
    {"tipo": "tilde", "fragmento": "La experimentación en", "correccion": "La experimentación en", "regla": "?"},
    {"tipo": "ortografia", "fragmento": "cachorro", "correccion": "cachorros", "regla": "?"},
]
# Con un tipo fuera del esquema la respuesta entera es inválida: eso es «no se pudo revisar», no «sin errores».
VALIDAS = [e for e in ALUCINACIONES if e["tipo"] != "ortografia"]
MENSAJES = [
    "¿Puedes corregir mi párrafo?",
    PARRAFO,
    "Hemos visto párrafo analizante y acentuación",
    "no las veo",
    "no entiendo",
]


def falso(errores):
    return lambda sistema, usuario: json.dumps({"errores": errores})


def prueba_verificador() -> None:
    assert r.verificar(PARRAFO, ALUCINACIONES) == []
    # Con las tildes quitadas a propósito, las tres correcciones reales pasan.
    reales = [
        {"tipo": "tilde", "fragmento": "numero", "correccion": "número", "regla": "esdrújula"},
        {"tipo": "tilde", "fragmento": "tambien", "correccion": "también", "regla": "aguda en n"},
        {"tipo": "tilde", "fragmento": "tecnologia", "correccion": "tecnología", "regla": "hiato"},
    ]
    ok = r.verificar(SIN_TILDES, reales + ALUCINACIONES)
    assert [e["correccion"] for e in ok] == ["número", "también", "tecnología"], ok
    assert [e["clase"] for e in ok] == ["esdrújula", "aguda", "hiato"]
    # Puntuación y concordancia se muestran aunque el alumno no nombre el tema.
    punt = r.verificar(PARRAFO, [{"tipo": "puntuacion", "fragmento": "por eso, la medicina", "correccion": "; por eso, la medicina", "regla": "x"}])
    assert len(punt) == 1 and punt[0]["tipo"] == "puntuacion"
    estado = {"huella": "x", "texto": PARRAFO, "errores": punt}
    assert [e["tipo"] for e in r.visibles(estado, [])] == ["puntuacion"]
    nota = r.nota_revision({"huella": "x", "errores": []}, MENSAJES[:2], "pista")
    assert "No encontré errores de tildes" in nota and "temas ha visto" not in nota, nota


def prueba_revision_en_el_hilo() -> None:
    """Las alucinaciones del PDF no llegan al modelo: la nota dice que no hay errores de tildes."""
    estado = None
    for n in range(2, len(MENSAJES) + 1):
        usuarios = MENSAJES[:n]
        estado = r.revisar_hilo(usuarios, estado, falso(VALIDAS))
    assert estado and estado["errores"] == []
    nota = r.nota_revision(estado, MENSAJES, "pista")
    assert "No encontré errores de tildes en tu texto" in nota and "Error actual" not in nota, nota
    # Con el texto sin tildes: una sola detección, un error a la vez, y avanza al resolverlo.
    llamadas = []

    def contar(sistema, usuario):
        llamadas.append(1)
        return falso([{"tipo": "tilde", "fragmento": "numero", "correccion": "número", "regla": "esdrújula"},
                      {"tipo": "tilde", "fragmento": "tambien", "correccion": "también", "regla": "aguda"}])(sistema, usuario)

    hilo = ["Revisa mi párrafo", SIN_TILDES, "Vimos acentuación"]
    estado = r.revisar_hilo(hilo, None, contar)
    nota = r.nota_revision(estado, hilo, "pista")
    assert "2 error(es)" in nota and "<entrada_estudiante>numero</entrada_estudiante> → <entrada_estudiante>número</entrada_estudiante>" in nota and "oración 1" in nota, nota
    hilo.append("ya sé: número")
    estado = r.revisar_hilo(hilo, estado, contar)
    assert len(llamadas) == _config_flujo.DETECCIONES_TEXTO
    assert "<entrada_estudiante>tambien</entrada_estudiante> → <entrada_estudiante>también</entrada_estudiante>" in r.nota_revision(estado, hilo, "pista")
    r.marcar_mostrado(estado, hilo)
    assert "No quedan errores" in r.nota_revision(estado, hilo, "pista")
    # Sin pedido de revisión no hay revisión.
    assert r.revisar_hilo([SIN_TILDES], None, contar) is None


def prueba_integracion_fluir() -> None:
    """fluir pasa la revisión verificada al modelo y la guarda en el estado de la sesión, junto al quiz."""
    vistos = []
    guardados = {n: getattr(rp, n) for n in ("buscar", "pedir_flujo", "hablar", "generar")}
    texto = "No encontré errores de tildes en tu texto. Revisemos ahora la estructura del párrafo analizante."
    try:
        rp.buscar = lambda q: [{"passage_id": "p1", "page": 16, "title": "Acentuación", "text": "x", "score": 0.8}]

        def flujo(body):
            vistos.append("\n".join(p.get("text") or "" for c in body["contents"][-1:] for p in c["parts"]))
            # La nota del servidor nunca va dentro de un mensaje del estudiante.
            assert "Revisión verificada" not in json.dumps(
                [c for c in body["contents"] if c["role"] == "user"], ensure_ascii=False)
            return iter([{"text": texto}, {"fin": "STOP"}])

        rp.pedir_flujo = flujo
        rp.hablar = lambda *a, **k: texto
        rp.generar = lambda *a, **k: json.dumps({"errores": VALIDAS})
        prueba = {"tema": "x", "preguntas": [], "anteriores": [{"tema": "viejo"}]}
        mensajes = []
        for m in MENSAJES:
            mensajes.append({"role": "user", "content": m})
            fin = [e for e in rp.fluir({"messages": mensajes, "prueba": prueba}) if e["tipo"] == "fin"][0]
            mensajes.append({"role": "assistant", "content": fin["texto"]})
            prueba = fin.get("prueba") or prueba
    finally:
        for nombre, valor in guardados.items():
            setattr(rp, nombre, valor)
    assert "Revisión verificada" not in vistos[0]
    assert all("Revisión verificada" in v and "No encontré errores de tildes" in v for v in vistos[2:]), vistos[2]
    assert not any(re.search(r"tecnologia|peró|sufran", v) for v in vistos[1:])
    assert prueba["revision"]["errores"] == [] and prueba["anteriores"] == [{"tema": "viejo"}]


def prueba_respuesta_corta() -> None:
    """E10: la respuesta corta del alumno con una tilde omitida recibe una nota verificada."""
    assert r.es_respuesta_corta("Nosotros nos entretuvimos con el ultimo capitulo", "¿Cómo lo conjugarías?")
    assert not r.es_respuesta_corta("¿Y eso?", "¿Cómo lo conjugarías?")
    assert not r.es_respuesta_corta("B", "¿Cuál es la opción?")
    nota, errores = r.nota_respuesta(
        "Nosotros nos entretuvimos con el ultimo capitulo",
        falso([{"tipo": "tilde", "fragmento": "ultimo", "correccion": "último", "regla": "aguda"},
               {"tipo": "tilde", "fragmento": "capitulo", "correccion": "capítulo", "regla": "aguda"},
               {"tipo": "tilde", "fragmento": "entretuvimos", "correccion": "entretuvímos", "regla": "aguda"}]),
    )
    assert [e["correccion"] for e in errores] == ["último", "capítulo"], errores
    assert "Nota ortográfica verificada" in nota
    assert r.nota_respuesta("Nosotros nos entretuvimos toda la tarde", falso([]))[0] == ""


def prueba_e10_fluir() -> None:
    """E10 (docente #4): el modelo recibe la nota de la tilde omitida en la respuesta del alumno."""
    vistos = []
    guardados = {n: getattr(rp, n) for n in ("buscar", "pedir_flujo", "hablar", "generar")}
    texto = "¡Muy bien conjugado! Solo un detalle: «último» y «capítulo» llevan tilde porque son esdrújulas."
    try:
        rp.buscar = lambda q: [{"passage_id": "p1", "page": 165, "title": "Verbo", "text": "x", "score": 0.8}]

        def flujo(body):
            vistos.append("\n".join(p.get("text") or "" for c in body["contents"][-1:] for p in c["parts"]))
            # La nota del servidor nunca va dentro de un mensaje del estudiante.
            assert "Revisión verificada" not in json.dumps(
                [c for c in body["contents"] if c["role"] == "user"], ensure_ascii=False)
            return iter([{"text": texto}, {"fin": "STOP"}])

        rp.pedir_flujo = flujo
        rp.hablar = lambda *a, **k: texto
        rp.generar = lambda *a, **k: json.dumps({"errores": [{"tipo": "tilde", "fragmento": "ultimo", "correccion": "último", "regla": "aguda"}]})
        mensajes = [
            {"role": "user", "content": "quiero practicar normativa"},
            {"role": "assistant", "content": "Reto de nivel 3: ¿cómo conjugas «entretener» en «Nosotros nos … toda la tarde»?"},
            {"role": "user", "content": "Nosotros nos entretuvimos toda la tarde con el ultimo capitulo"},
        ]
        list(rp.fluir({"messages": mensajes, "prueba": None}))
    finally:
        for nombre, valor in guardados.items():
            setattr(rp, nombre, valor)
    assert "Nota ortográfica verificada" in vistos[-1] and "«ultimo» → «último»" in vistos[-1], vistos[-1][-300:]


def prueba_regla_de_la_clase() -> None:
    """T60: la regla de una tilde sale de la clase verificada, no de la frase del modelo."""
    propuesto = [{"tipo": "tilde", "fragmento": "tecnologia", "correccion": "tecnología", "regla": "llana terminada en vocal"}]
    error = r.verificar("La tecnologia avanza.", propuesto)[0]
    assert error["clase"] == "hiato", error
    assert error["regla"].startswith("Hiato acentual"), error["regla"]
    assert "llana" not in error["regla"], error["regla"]


PRUEBAS_DOCENTE = [prueba_verificador, prueba_revision_en_el_hilo, prueba_integracion_fluir, prueba_respuesta_corta, prueba_e10_fluir,
                   prueba_regla_de_la_clase]


def main() -> None:
    for prueba in PRUEBAS_DOCENTE:
        prueba()
    print("revision: alucinaciones del 4/12 descartadas · un error a la vez · nota en la respuesta corta")


if __name__ == "__main__":
    main()
