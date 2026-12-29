"""¿La respuesta de Luna copia un tramo largo de sus instrucciones (prompts/eduka.txt)? (tarea 21, paso 5)

Se compara por palabras (sin mayúsculas ni signos): cuenta cada palabra de la respuesta que forma parte de una racha de
al menos TRAMO palabras seguidas que también están seguidas en las instrucciones. Copia si son LARGO o más. Una frase
corta en común (dos o tres órdenes parecidas) no llega; un bloque de las instrucciones, sí.

`quitar` es el último recurso, cuando la reescritura sigue copiando o no llegó: saca las frases que tienen una racha.
"""
from __future__ import annotations

import re

TRAMO = 8    # palabras seguidas en común para que cuente como copiado
LARGO = 30   # palabras copiadas desde las que la respuesta muestra las instrucciones
_PALABRA = re.compile(r"\w+")
_FRASE = re.compile(r"[^.!?…\n]+[.!?…]*\s*|\n+")
_GRAMAS: dict[str, set] = {}


def _palabras(texto: str) -> list[re.Match]:
    return list(_PALABRA.finditer(texto or ""))


def _gramas(instrucciones: str) -> set:
    if instrucciones not in _GRAMAS:
        palabras = [m.group().casefold() for m in _palabras(instrucciones)]
        _GRAMAS[instrucciones] = {tuple(palabras[i:i + TRAMO]) for i in range(len(palabras) - TRAMO + 1)}
    return _GRAMAS[instrucciones]


def _copiadas(texto: str, instrucciones: str) -> list[re.Match]:
    """Las palabras de `texto` que están en una racha copiada de las instrucciones."""
    palabras, gramas = _palabras(texto), _gramas(instrucciones)
    claves = [m.group().casefold() for m in palabras]
    marcadas = set()
    for i in range(len(claves) - TRAMO + 1):
        if tuple(claves[i:i + TRAMO]) in gramas:
            marcadas.update(range(i, i + TRAMO))
    return [palabras[i] for i in sorted(marcadas)]


def copia(texto: str, instrucciones: str) -> bool:
    return len(_copiadas(texto, instrucciones)) >= LARGO


def quitar(texto: str, instrucciones: str) -> str:
    """El texto sin las frases que tienen palabras copiadas de las instrucciones."""
    lugares = {m.start() for m in _copiadas(texto, instrucciones)}
    quedan = []
    for frase in _FRASE.finditer(texto or ""):
        if not any(frase.start() <= lugar < frase.end() for lugar in lugares):
            quedan.append(frase.group())
    return re.sub(r"\n{3,}", "\n\n", "".join(quedan)).strip()
