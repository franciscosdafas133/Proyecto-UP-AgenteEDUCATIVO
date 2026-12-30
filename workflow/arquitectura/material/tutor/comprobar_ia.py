"""La parte de comprobar.py que lee la IA (prompts/comparar.txt): qué punto pendiente mira y qué le manda.

Va aparte para que comprobar.py no pase de 300 líneas. Una sola llamada, sobre el punto pendiente cuyo error o
corrección se parece más a lo que escribió, o el actual. Si el punto tiene correcciones alternativas (signos distintos
que dos lecturas pusieron en el mismo lugar), también van como correctas.
"""
from __future__ import annotations

import difflib
import json

from tutor import comprobar as C
from tutor import mesa as M
from tutor import modelo


def mas_probable(trabajo: dict, respuesta: str) -> dict:
    """El punto pendiente cuyo error o corrección se parece más a una palabra que escribió; si ninguno, el actual."""
    pendientes = [p for p in trabajo["puntos"] if p["estado"] in M.ABIERTOS]
    palabras = [C._plegar(t) for t in C._solo(respuesta) if C._es_palabra(t)]

    def parecido(p: dict) -> float:
        del_lugar = [C._plegar(t) for t in C._solo(p["fragmento"] + " " + p["correccion"]) if C._es_palabra(t)]
        return max((difflib.SequenceMatcher(None, a, b).ratio() for a in palabras for b in del_lugar), default=0.0)
    mejor = max(pendientes, key=parecido)   # en empate, el primero: el actual
    return mejor if trabajo["clase"] == "texto" and parecido(mejor) >= C.PARECIDO else pendientes[0]


def datos(respuesta: str, trabajo: dict, punto: dict, pregunta: str = "") -> str:
    partes = {"TRABAJO": {k: trabajo[k] for k in ("clase", "texto", "pregunta")},
              "PUNTO": {"tipo": punto["tipo"], "lugar": punto["fragmento"], "respuesta_correcta": punto["correccion"],
                        "regla": punto["cita"], "por_que": punto["por_que"],
                        **({"otra_correcta": punto["alternativas"]} if punto.get("alternativas") else {})},
              **({"PREGUNTA_DEL_TUTOR": pregunta[-600:]} if pregunta else {}), "MENSAJE": respuesta}
    return "\n\n".join(f"{k}:\n{json.dumps(v, ensure_ascii=False)}" for k, v in partes.items())


def con_ia(respuesta: str, trabajo: dict, punto: dict, pregunta: str = "") -> dict:
    try:
        leido = modelo.objeto(C.INSTRUCCIONES, [modelo.usuario(datos(respuesta, trabajo, punto, pregunta))], "comparar",
                              C.ESQUEMA, uso="revisar")
    except (modelo.SinTiempo, modelo.Limite, modelo.Caida):
        return C._salida("no_se_pudo")
    resultado, razon = leido.get("resultado"), leido.get("razon")
    if resultado not in C.RESULTADOS or razon not in C.RAZONES:
        return C._salida("no_se_pudo")
    puntos = [] if resultado == "no_responde" else [{"trabajo": trabajo["id"], "n": punto["n"], "resultado": resultado}]
    return C._salida(resultado, razon, puntos)
