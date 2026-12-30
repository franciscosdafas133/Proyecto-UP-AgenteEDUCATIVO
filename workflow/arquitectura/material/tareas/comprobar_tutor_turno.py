#!/usr/bin/env python3
"""Tarea 01 de la versión nueva (tutor): la página habla con ella, sin red (desde la 06 responde Luna: aquí, un doble).

Comprueba que se elige solo con PLUMA_FLUJO=tutor, que emite el trozo y el fin del contrato, que conserva las demás
claves de la sesión y que regenerar responde igual.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

import agente  # noqa: E402
import config  # noqa: E402
import quiz  # noqa: E402
import responder_pluma as RP  # noqa: E402
from tutor import modelo, turno  # noqa: E402

RESPUESTA = "¡Hola! ¿En qué te ayudo?"
# Luna es un doble: la tarea 06 comprueba lo que recibe y cómo se arman sus respuestas.
modelo.vuelta = lambda *args, **opciones: modelo.Respuesta(texto=RESPUESTA)

HOLA = {"messages": [{"role": "user", "content": "hola"}], "prueba": {}}


def con_flujo(valor):
    config.FLUJO = valor


def eventos(data):
    return list(RP.fluir(data))


def prueba_hola_con_tutor() -> None:
    con_flujo("tutor")
    assert turno.usa(HOLA)
    salida = eventos(HOLA)
    assert [e["tipo"] for e in salida] == ["trozo", "fin"], salida
    trozo, fin = salida
    assert trozo["texto"].startswith(RESPUESTA) and fin["texto"] == trozo["texto"]
    assert fin["estado"] == "ok" and fin["texto"].endswith("Fuente: ninguna.")
    for clave in ("pasajes", "latencia_ms", "politica", "traza_pasajes", "prueba"):
        assert clave in fin, clave
    assert fin["politica"] == "conversar"
    assert set(fin["traza_pasajes"]) == {"recuperados", "enviados", "citados"}
    assert fin["prueba"]["tutor"]["version"] == 1


def prueba_agente_no_usa_tutor() -> None:
    con_flujo("agente")
    assert not turno.usa(HOLA)
    antes = agente.fluir, agente.usa_agente
    agente.usa_agente = lambda data: True
    agente.fluir = lambda data: iter([{"tipo": "trozo", "texto": "actual"}, {"tipo": "fin", "estado": "ok", "texto": "actual"}])
    try:
        assert eventos(HOLA)[-1]["texto"] == "actual", "con FLUJO=agente contesta la versión actual"
    finally:
        agente.fluir, agente.usa_agente = antes


def prueba_otras_claves_vuelven_iguales() -> None:
    con_flujo("tutor")
    guardado = {"revision": {"texto": "x", "pendientes": [1]}, "agente": {"ejercicio": None}, "otra": [1, 2]}
    fin = eventos({**HOLA, "prueba": dict(guardado)})[-1]
    assert {k: v for k, v in fin["prueba"].items() if k != "tutor"} == guardado
    assert "tutor" in fin["prueba"]


def prueba_regenerar() -> None:
    con_flujo("tutor")
    primero = eventos(HOLA)[-1]
    # Regenerar: la misma conversación sin la última respuesta, con la sesión que dejó el turno anterior.
    otra = eventos({"messages": [{"role": "user", "content": "hola"}], "prueba": primero["prueba"]})[-1]
    assert otra["estado"] == "ok" and otra["texto"] == primero["texto"]
    sin_antes = lambda m: {k: v for k, v in m.items() if k != "antes"}   # tarea 15: `antes` es el inicio de cada turno
    assert sin_antes(otra["prueba"]["tutor"]) == sin_antes(primero["prueba"]["tutor"])


def prueba_archivo_lo_atiende_luna() -> None:
    # Desde la tarea 20 el archivo lo lee el tutor y responde Luna (aquí, el doble); los detalles en comprobar_tutor_archivos.
    con_flujo("tutor")
    data = {**HOLA, "adjunto": {"nombre": "tarea.txt", "tipo": "texto", "texto": "El baul"}}
    assert turno.usa(data), "los archivos los atiende la misma versión"
    fin = eventos(data)[-1]
    assert fin["texto"].startswith(RESPUESTA) and fin["estado"] == "ok"


def prueba_quiz_en_curso_no_usa_tutor() -> None:
    con_flujo("tutor")
    en_curso = {"tema": "tildes", "indice": 0, "preguntas": [{"p": 1}]}
    assert not turno.usa({**HOLA, "prueba": en_curso})
    quiz.fijar_estado(None)


def prueba_sesion_rota_se_abre_vacia() -> None:
    con_flujo("tutor")
    for rota in (None, "x", {"tutor": "roto"}, {"tutor": {"version": 0}}):
        fin = eventos({**HOLA, "prueba": rota})[-1]
        assert fin["estado"] == "ok" and fin["prueba"]["tutor"]["version"] == 1, rota


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 01")
