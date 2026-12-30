"""¿Qué escribió el alumno en el lugar de cada punto? Solo código, sin IA (arreglo de fondo tras la ronda 4).

Su mensaje se alinea con el texto del trabajo pieza por pieza (palabras y signos, sin tildes ni mayúsculas, como en
comprobar.py). El lugar de un punto en su mensaje queda entre las piezas alineadas más cercanas a cada lado (las
anclas); entre el ancla y el punto solo pueden quedar lugares de otros puntos, que se leen a la vez. Un lado sin ancla
(el borde del texto, o una pieza que el alumno cambió) queda abierto: hace falta al menos un ancla. Lo que hay entre las
anclas se lee como en comprobar.py: la corrección (o una alternativa), lo que estaba mal o la tilde mal puesta.

- Si entre las anclas está justo eso, es lo que escribió en ese lugar.
- Si sobra algo junto al lugar: sobran solo signos y en todas las lecturas está la corrección, la corrigió («tía,»);
  en alguna lectura sigue lo que estaba mal (sobre signos o palabras), el error sigue ahí. Lo demás no se sabe.
- Nunca se da por corregido un lugar donde también se puede leer el error.

Así se reconoce una corrección dentro de una oración reescrita, de un texto pegado otra vez con palabras del chat o de
una versión nueva, con varios puntos a la vez. Una palabra suelta no tiene anclas: la lee comprobar.py como siempre.
"""
from __future__ import annotations

import difflib
from functools import lru_cache

from tutor import comprobar as C
from tutor import mesa as M

TOPE = 40           # piezas de su mensaje que se miran en el lugar de un punto
TOPE_LECTURAS = 24  # maneras de leer un mismo lugar que se guardan
TOPE_PIEZAS = 4000  # un texto más largo no se alinea (un archivo de 6000 letras tiene unas 1200)


def _mapa(texto: list, mensaje: list) -> dict[int, int]:
    """Pieza del texto -> pieza del mensaje, donde coinciden sin tildes ni mayúsculas."""
    a, b = [C._plegar(p) for p, _, _ in texto], [C._plegar(p) for p, _, _ in mensaje]
    mapa = {}
    for i, j, largo in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        mapa.update({i + k: j + k for k in range(largo)})
    return mapa


def _ancla(k: int, paso: int, huecos: list[dict], mapa: dict, total: int) -> tuple[int | None, list[dict]]:
    """(pieza alineada más cercana hacia `paso`, o None si el lado queda abierto; lugares de otros puntos saltados)."""
    saltados = []
    while 0 <= k < total:
        if k in mapa:
            return k, saltados
        hueco = next((h for h in huecos if h["desde"] <= k < h["hasta"]), None)
        if hueco is None:
            return None, saltados
        saltados.append(hueco)
        k = hueco["desde"] - 1 if paso < 0 else hueco["hasta"]
    return None, saltados


def _lecturas(elementos: list[dict], r: list[str]) -> list[tuple[int, int, tuple]]:
    """(inicio, fin, llenos) de cada manera de leer todos los `elementos` seguidos dentro de `r`."""
    @lru_cache(maxsize=None)
    def desde(i: int, j: int) -> tuple:
        if i == len(elementos):
            return ((j, ()),)
        salida = []
        for fin, lleno in C._opciones(elementos[i], r, j):
            salida += [(final, ((lleno[0], lleno[1], j, fin),) + resto) for final, resto in desde(i + 1, fin)]
        return tuple(salida[:TOPE_LECTURAS])
    return [(j, fin, llenos) for j in range(len(r) + 1) for fin, llenos in desde(0, j)]


def _clase(n: int, lecturas: list, izq: bool, der: bool, r: list[str]):
    """La clase del punto `n` y su lugar en `r`, o None si no se sabe (ver arriba)."""
    justas, con_signos, con_palabras = [], [], []
    for inicio, fin, llenos in lecturas:
        de_n = next(((clase, a, b) for m, clase, a, b in llenos if m == n), None)
        sobra = (r[:inicio] if izq else []) + (r[fin:] if der else [])
        if de_n is None:
            continue
        lista = justas if not sobra else con_signos if not any(map(C._es_palabra, sobra)) else con_palabras
        lista.append(de_n)
    if justas:
        return justas[0] if len({c for c, _, _ in justas}) == 1 else None
    if any(c in ("f", "casi") for c, _, _ in con_signos + con_palabras):
        return next(x for x in con_signos + con_palabras if x[0] in ("f", "casi")) \
            if not any(c == "c" for c, _, _ in con_signos) else None
    return con_signos[0] if con_signos and all(c == "c" for c, _, _ in con_signos) else None


def leer(trabajo: dict, mensaje: str) -> dict[int, tuple[str, int, int]]:
    """{n: (clase, inicio, fin)} de cada punto abierto cuyo lugar se ve en `mensaje`. Clase: "c" (su corrección o una
    alternativa), "f" (lo que estaba mal), "casi" (la tilde en otra letra); inicio y fin, en `mensaje`."""
    if not isinstance(mensaje, str) or trabajo.get("clase") != "texto":
        return {}
    texto, mensaje_p = C._piezas(trabajo["texto"]), C._piezas(mensaje)
    if not texto or not mensaje_p or len(mensaje_p) > TOPE_PIEZAS or len(texto) > TOPE_PIEZAS:
        return {}
    huecos = [e for e in C._elementos(trabajo) if "n" in e]
    mapa, r = _mapa(texto, mensaje_p), [p for p, _, _ in mensaje_p]
    salida = {}
    for hueco in (h for h in huecos if h["abierto"]):
        izq, antes = _ancla(hueco["desde"] - 1, -1, huecos, mapa, len(texto))
        der, despues = _ancla(hueco["hasta"], 1, huecos, mapa, len(texto))
        if izq is None and der is None:
            continue
        hasta = mapa[der] if der is not None else min(len(r), mapa[izq] + 1 + TOPE)
        desde = mapa[izq] + 1 if izq is not None else max(0, hasta - TOPE)
        if not 0 < hasta - desde <= TOPE and not (hasta == desde and izq is not None and der is not None):
            continue
        elementos = antes[::-1] + [hueco] + despues
        visto = _clase(hueco["n"], _lecturas(elementos, r[desde:hasta]), izq is not None, der is not None,
                       r[desde:hasta])
        if visto:
            clase, a, b = visto
            salida[hueco["n"]] = (clase, *_lugar(mensaje, mensaje_p, desde + a, desde + b))
    return salida


def _lugar(mensaje: str, piezas: list, a: int, b: int) -> tuple[int, int]:
    """Las letras de las piezas a..b-1 del mensaje; un lugar vacío, justo antes de la pieza `a`."""
    if b > a:
        return piezas[a][1], piezas[b - 1][2]
    inicio = piezas[a][1] if a < len(piezas) else len(mensaje)
    return inicio, inicio


def veredicto(trabajo: dict, mensaje: str) -> dict | None:
    """{n: "corrige" o "no"} para comprobar.py: lo corregido en su lugar y la tilde puesta en otra letra. None si no
    corrigió nada en su lugar (repetir el error, o no tocarlo, lo lee la IA como siempre)."""
    abiertos = {p["n"] for p in trabajo["puntos"] if p["estado"] in M.ABIERTOS}
    leidos = {n: {"c": "corrige", "casi": "no"}.get(clase) for n, (clase, _, _) in leer(trabajo, mensaje).items()
              if n in abiertos}
    leidos = {n: x for n, x in leidos.items() if x}
    return leidos if "corrige" in leidos.values() else None
