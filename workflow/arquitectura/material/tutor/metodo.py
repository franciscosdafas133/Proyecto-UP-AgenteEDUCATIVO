"""La escalera de ayudas: el método de PLAN/1-PROCESO.md («El método»), en un solo lugar.

Dado un trabajo y lo que pasó con su punto, dice cómo queda el punto y qué ayuda toca. Funciones puras: sin IA, sin
frases para el alumno y sin llamar a nadie. No cambia lo que recibe.

| Ayuda    | Lleva                                    | Nunca lleva                          |
| 1        | tipo general y oración                   | subtipo, palabra, regla, corrección  |
| 2        | + la regla del manual, con su palabra    | la corrección                        |
|          |   corregida tapada                       |                                      |
| 3        | + dónde está                             | la corrección                        |
| solución | corrección, regla, página y por qué      | —                                    |
"""
from __future__ import annotations

import copy
import re
from typing import Callable

PEDIR_RESPUESTA_AVANZA = True  # Por confirmar con la docente: pedir la respuesta da la ayuda siguiente.

SUCESOS = ("abre", "se_trabo", "pide_respuesta", "fallo", "encuentra", "parcial", "corrige")
ABIERTOS = ("pendiente", "encontrado")
MAX_AYUDAS, MAX_FALLOS = 3, 2
TAPA = "___"


# --- La ayuda de cada nivel -------------------------------------------------------------------------------------

def _palabras(texto: str) -> list[str]:
    return re.findall(r"\w+", texto.lower())


def _tapar(cita: str, punto: dict) -> str:
    """La cita con la corrección y cada palabra que cambió respecto de lo que escribió, tapadas."""
    escrito = set(_palabras(punto["fragmento"]))
    tapar = [punto["correccion"]] + [p for p in _palabras(punto["correccion"]) if p not in escrito]
    for palabra in sorted({p.strip() for p in tapar if p.strip()}, key=len, reverse=True):
        cita = re.sub(rf"(?<!\w){re.escape(palabra)}(?!\w)", TAPA, cita, flags=re.IGNORECASE)
    return cita


def ayuda_para(punto: dict, nivel, oracion: str) -> dict:
    """La Ayuda del nivel 1, 2, 3 o "solucion", solo con lo que ese nivel permite.

    La oración la arma quien llama (`revisar.oraciones`): aquí no se cortan oraciones.
    """
    ayuda = {"nivel": nivel, "tipo": punto["tipo"], "oracion": oracion}
    if nivel == "solucion":
        return {**ayuda, "regla": punto["cita"], "lugar": punto["fragmento"], "correccion": punto["correccion"],
                "por_que": punto["por_que"], "pagina": punto["pagina"]}
    if nivel not in (1, 2, 3):
        raise ValueError(f"nivel de ayuda desconocido: {nivel!r}")
    if nivel >= 2:
        ayuda["regla"] = _tapar(punto["cita"], punto)
    if nivel == 3:
        ayuda["lugar"] = punto["fragmento"]
    return ayuda


# --- Lo que pasa con un punto -----------------------------------------------------------------------------------

def _subir(punto: dict) -> object:
    """La ayuda siguiente; después de la 3, la solución."""
    if punto["ayudas"] >= MAX_AYUDAS:
        punto["estado"] = "explicado"
        return "solucion"
    punto["ayudas"] += 1
    return punto["ayudas"]


def _abrir(punto: dict) -> int:
    """Al abrir un punto se da la ayuda 1, con su cuenta en cero. Si ya estaba abierto, repite su nivel."""
    if punto["ayudas"] == 0:
        punto["ayudas"], punto["fallos"] = 1, 0
    return punto["ayudas"]


def paso(punto: dict, suceso: str) -> tuple[dict, object]:
    """El punto actualizado y el nivel que toca (1-3, "solucion" o None si el punto quedó resuelto)."""
    punto = copy.deepcopy(punto)
    if suceso == "abre":
        return punto, _abrir(punto)
    if suceso == "se_trabo" or (suceso == "pide_respuesta" and PEDIR_RESPUESTA_AVANZA):
        return punto, _subir(punto)
    if suceso == "pide_respuesta":
        return punto, max(1, punto["ayudas"])
    if suceso == "fallo":
        punto["fallos"] = min(MAX_FALLOS, punto["fallos"] + 1)
        if punto["fallos"] >= MAX_FALLOS:
            punto["estado"] = "explicado"
            return punto, "solucion"
        return punto, _subir(punto)
    if suceso in ("encuentra", "parcial"):  # se le reconoce y no cuenta nada
        if suceso == "encuentra":
            punto["estado"] = "encontrado"
        return punto, max(1, punto["ayudas"])
    if suceso == "corrige":
        punto["estado"] = "resuelto"
        return punto, None
    raise ValueError(f"suceso desconocido: {suceso!r}")


# --- Lo que pasa con el trabajo ---------------------------------------------------------------------------------

def _actual(trabajo: dict) -> dict | None:
    return next((p for p in trabajo["puntos"] if p["estado"] in ABIERTOS), None)


def avanzar(trabajo: dict, suceso: str, n: int | None = None,
            oracion_de: Callable[[dict], str] | None = None) -> tuple[dict, dict | str]:
    """El trabajo con el punto actualizado y la Ayuda que toca, o "terminado" si no queda ningún punto abierto.

    `n` elige el punto cuando lo que pasó no es con el actual (p. ej. corrige otro). Si el punto quedó resuelto, se
    abre el siguiente y se da su ayuda 1. `oracion_de(punto)` da la oración del punto; sin ella va el texto entero.
    """
    if suceso not in SUCESOS:
        raise ValueError(f"suceso desconocido: {suceso!r}")
    trabajo = copy.deepcopy(trabajo)
    actual = _actual(trabajo)
    elegido = actual if n is None else next((p for p in trabajo["puntos"] if p["n"] == n), None)
    if elegido is None or (elegido is not actual and suceso != "corrige"):
        elegido = actual
    if elegido is None:
        return trabajo, "terminado"
    nuevo, nivel = paso(elegido, suceso)
    trabajo["puntos"] = [nuevo if p is elegido else p for p in trabajo["puntos"]]
    if nivel == "solucion" or (nivel is not None and elegido is actual):
        return trabajo, ayuda_para(nuevo, nivel, _oracion_de(trabajo, oracion_de)(nuevo))
    return _siguiente(trabajo, _oracion_de(trabajo, oracion_de))


def _oracion_de(trabajo: dict, oracion_de) -> Callable[[dict], str]:
    return oracion_de if oracion_de is not None else (lambda _punto: trabajo["texto"])


def _siguiente(trabajo: dict, oracion_de: Callable[[dict], str]) -> tuple[dict, dict | str]:
    """La ayuda del punto abierto, abriéndolo si hace falta; "terminado" si no queda ninguno."""
    actual = _actual(trabajo)
    if actual is None:
        return trabajo, "terminado"
    nuevo, nivel = paso(actual, "abre")
    trabajo["puntos"] = [nuevo if p is actual else p for p in trabajo["puntos"]]
    return trabajo, ayuda_para(nuevo, nivel, oracion_de(nuevo))
