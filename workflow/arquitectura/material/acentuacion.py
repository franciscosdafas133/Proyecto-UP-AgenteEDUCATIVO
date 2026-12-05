#!/usr/bin/env python3
"""Reglas generales de acentuación del manual (pp. 12-16), sin modelo.

Sirve para verificar una corrección de tilde que propone el modelo: el modelo dice qué palabra
y cómo; el código comprueba que la corrección cumple la regla y que lo que escribió el alumno no.

- Agudas: llevan tilde si terminan en vocal, en n o en s (no si la n o la s van tras otra consonante).
- Llanas: llevan tilde si NO terminan en vocal, n o s (y también en consonante + s: bíceps).
- Esdrújulas y sobresdrújulas: siempre.
- Hiato con vocal cerrada tónica junto a una abierta: siempre (día, raíz, tecnología, baúl).
- Monosílabos: no llevan tilde, salvo la diacrítica, que no se puede probar por regla.

La sílaba tónica sale de la corrección: si trae tilde, es esa vocal; si no, la que dicta la regla
(llana si termina en vocal, n o s; aguda en lo demás).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

ABIERTAS = set("aeo")
CERRADAS = set("iuü")
VOCALES = ABIERTAS | CERRADAS
CON_TILDE = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u"}
PONER_TILDE = {v: k for k, v in CON_TILDE.items()}

# Palabras que se distinguen solo por la tilde (diacrítica) y formas tónicas de interrogativos.
DIACRITICAS = set(
    "tu el mi te se de si mas aun que quien quienes cual cuales como cuando donde cuanto cuanta cuantos cuantas "
    "solo este esta estos estas ese esa esos esas aquel aquella aquellos aquellas o".split()
)


def sin_tildes(palabra: str) -> str:
    return "".join(CON_TILDE.get(c, c) for c in palabra)


def solo_difiere_en_tildes(a: str, b: str) -> bool:
    return a != b and sin_tildes(a.casefold()) == sin_tildes(b.casefold())


def _vocales(palabra: str) -> list[int]:
    """Posiciones que son vocal (núcleo posible). La u de que/qui/gue/gui no suena; la y final sí."""
    w = palabra
    posiciones = []
    for i, c in enumerate(w):
        base = CON_TILDE.get(c, c)
        if base not in VOCALES:
            if c == "y" and i == len(w) - 1 and i > 0 and CON_TILDE.get(w[i - 1], w[i - 1]) in VOCALES:
                posiciones.append(i)  # rey, hoy, muy: forma diptongo con la anterior
            continue
        if base == "u" and c == "u" and i > 0 and w[i - 1] in "qg" and i + 1 < len(w) and CON_TILDE.get(w[i + 1], w[i + 1]) in "ei":
            continue
        posiciones.append(i)
    return posiciones


def _adyacentes(palabra: str, i: int, j: int) -> bool:
    """Dos vocales seguidas, o separadas solo por h (pro-hi-bir, a-hí)."""
    entre = palabra[i + 1 : j]
    return entre == "" or entre == "h"


def nucleos(palabra: str, tonica: int | None = None) -> list[list[int]]:
    """Agrupa las vocales en núcleos silábicos. Una cerrada tónica junto a una abierta hace hiato."""
    w = palabra.casefold()
    grupos: list[list[int]] = []
    for pos in _vocales(w):
        if grupos and _adyacentes(w, grupos[-1][-1], pos):
            prev = grupos[-1][-1]
            a, b = CON_TILDE.get(w[prev], w[prev]), CON_TILDE.get(w[pos], w[pos])
            if a == "y":
                a = "i"
            if b == "y":
                b = "i"
            acentuada = lambda k: w[k] in "íú" or (k == tonica and CON_TILDE.get(w[k], w[k]) in CERRADAS)  # noqa: E731
            hiato = a == b or (a in ABIERTAS and b in ABIERTAS) or (
                (a in CERRADAS and b in ABIERTAS and acentuada(prev)) or (a in ABIERTAS and b in CERRADAS and acentuada(pos))
            )
            if not hiato:
                grupos[-1].append(pos)
                continue
        grupos.append([pos])
    return grupos


def _termina_en_vocal_n_s(palabra: str) -> bool:
    w = sin_tildes(palabra.casefold())
    if not w:
        return False
    if w[-1] in "aeiou":
        return True
    if w[-1] in "ns":
        return len(w) == 1 or w[-2] in "aeiouü"
    return False


def _nucleo_de(grupo: list[int], palabra: str) -> int:
    """Vocal que lleva la tilde dentro de un núcleo: la abierta; entre dos cerradas, la segunda."""
    w = sin_tildes(palabra.casefold())
    abiertas = [i for i in grupo if w[i] in ABIERTAS]
    if abiertas:
        return abiertas[0]
    return grupo[-1] if w[grupo[-1]] != "y" else grupo[0]


def tonica_por_defecto(palabra: str) -> int | None:
    """Vocal tónica de una palabra escrita sin tilde, según la regla general."""
    base = sin_tildes(palabra.casefold())
    grupos = nucleos(base)
    if not grupos:
        return None
    if len(grupos) == 1:
        return _nucleo_de(grupos[0], base)
    grupo = grupos[-2] if _termina_en_vocal_n_s(base) else grupos[-1]
    return _nucleo_de(grupo, base)


def tonica_de(palabra: str) -> int | None:
    """Posición de la vocal tónica: la que lleva tilde o, si no hay, la de la regla general."""
    w = palabra.casefold()
    marcadas = [i for i, c in enumerate(w) if c in CON_TILDE]
    if len(marcadas) > 1:
        return None
    return marcadas[0] if marcadas else tonica_por_defecto(w)


def forma_correcta(palabra: str, tonica: int) -> str:
    """Cómo se escribe la palabra si la vocal tónica es la de la posición dada."""
    base = sin_tildes(palabra.casefold())
    if tonica is None or not (0 <= tonica < len(base)) or base[tonica] not in VOCALES:
        return base
    grupos = nucleos(base, tonica)
    indice = next((k for k, g in enumerate(grupos) if tonica in g), None)
    if indice is None:
        return base
    vocal = base[tonica]
    # Hiato con cerrada tónica junto a abierta: siempre lleva tilde.
    hiato = _hiato_acentual(base, tonica, grupos[indice])
    posicion = len(grupos) - indice  # 1 aguda, 2 llana, 3+ esdrújula
    if hiato:
        lleva = True
    elif len(grupos) == 1:
        lleva = False
    elif posicion == 1:
        lleva = _termina_en_vocal_n_s(base)
    elif posicion == 2:
        lleva = not _termina_en_vocal_n_s(base) or (base[-1] == "s" and base[-2] not in VOCALES)
    else:
        lleva = True
    if not lleva:
        return base
    return base[:tonica] + PONER_TILDE.get(vocal, vocal) + base[tonica + 1 :]


def _hiato_acentual(base: str, tonica: int, grupo: list[int]) -> bool:
    """Vocal cerrada tónica sola en su sílaba, pegada (o con h) a una abierta."""
    if base[tonica] not in "iu" or len(grupo) != 1:
        return False
    for j in (tonica - 2, tonica - 1, tonica + 1, tonica + 2):
        if 0 <= j < len(base) and base[j] in ABIERTAS and _adyacentes(base, min(j, tonica), max(j, tonica)):
            return True
    return False


def es_diacritica(palabra: str) -> bool:
    return sin_tildes(palabra.casefold()) in DIACRITICAS


def lexico_de(textos) -> Counter:
    """Frecuencia de cada palabra (en minúsculas) en un texto correcto, como el manual del curso."""
    cuenta: Counter = Counter()
    for texto in textos:
        cuenta.update(p.casefold() for p in palabras(str(texto or "").replace("|", "")))
    return cuenta


def verificar_palabra(original: str, correccion: str, lexico: Counter | None = None) -> tuple[bool, str]:
    """¿La corrección de tilde es válida? Devuelve (ok, clase o motivo).

    (a) solo difieren en las tildes; (b) la corrección cumple la regla para su sílaba tónica;
    (c) el original no la cumple para esa misma sílaba. Las diacríticas pasan con la marca «diacrítica».
    La regla no sabe cuál es la sílaba tónica real: «canon» y «canón» están bien escritas, cada una
    para su sílaba. Con el léxico del material se descarta mover la tónica de una palabra que el
    manual usa tal cual hacia una forma que el manual nunca usa (pero → peró, número → numero).
    """
    if not solo_difiere_en_tildes(original, correccion):
        return False, "no difieren solo en la tilde"
    marcadas = [i for i, c in enumerate(original.casefold()) if c in CON_TILDE]
    if marcadas and not any(c in CON_TILDE for c in correccion.casefold()):
        # Quitar una tilde que sobra no mueve la sílaba tónica (exámen → examen, dió → dio).
        if len(marcadas) != 1 or tonica_de(correccion) != marcadas[0]:
            return False, "quitar la tilde cambiaría la sílaba tónica"
    if lexico is not None and lexico[original.casefold()] >= MINIMO_LEXICO and lexico[correccion.casefold()] == 0:
        return False, "el material usa la forma del alumno y nunca la corrección"
    if es_diacritica(correccion):
        return True, "diacrítica"
    tonica = tonica_de(correccion)
    if tonica is None:
        return False, "más de una tilde"
    debida = forma_correcta(correccion, tonica)
    if debida != correccion.casefold():
        return False, f"la corrección no cumple la regla (sería «{debida}»)"
    if debida == original.casefold():
        return False, "el original ya cumple la regla"
    return True, clase(correccion)


def clase(palabra: str) -> str:
    base = palabra.casefold()
    tonica = tonica_de(base)
    if tonica is None:
        return "?"
    plano = sin_tildes(base)
    grupos = nucleos(plano, tonica)
    indice = next((k for k, g in enumerate(grupos) if tonica in g), 0)
    if len(grupos) > 1 and _hiato_acentual(plano, tonica, grupos[indice]):
        return "hiato"
    posicion = len(grupos) - indice
    return {1: "aguda", 2: "llana"}.get(posicion, "esdrújula") if len(grupos) > 1 else "monosílaba"


# Las palabras de los ejercicios del manual aparecen sin tilde a propósito, una vez cada una.
MINIMO_LEXICO = 2

PALABRA = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+")


def palabras(texto: str) -> list[str]:
    return PALABRA.findall(unicodedata.normalize("NFC", texto or ""))
