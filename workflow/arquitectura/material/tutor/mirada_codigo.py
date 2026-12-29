"""La parte de código de la mirada (pasos 1 y 2 de la tarea 13): ¿la respuesta trae la corrección de un punto
pendiente? Sin IA y sin listas de palabras.

La corrección revela solo si (a) va junto a una palabra vecina de la oración del alumno, o (b) va destacada como
respuesta: entre comillas, en negrita o cursiva, con mayúsculas en medio de la palabra («bAÚl», «MÁS») o separada en
trozos seguidos («ca-SAS», «c a s a s», «casa(s)»). Una palabra común suelta («¿Qué notas?») no revela.
No cuenta lo que el alumno ya escribió en el chat, comparado de la misma forma; el texto de sus trabajos no cuenta
como «ya lo escribió», porque ahí está el error.
"""
from __future__ import annotations

import re
import unicodedata

from tutor import mesa as M

ADORNOS = set("«»\"“”'‘’()[]*_")       # no cuentan al comparar palabras y signos seguidos
SEPARADORES = re.compile(r"[\s\-‐‑–—.,/+()*·_…]*")  # lo que puede haber entre los trozos de una palabra separada
_FICHA = re.compile(r"[^\W_]+|[^\w\s]|_")
_DESTACADO = re.compile(r"«[^»]*»|“[^”]*”|‘[^’]*’|\"[^\"\n]*\"|'[^'\n]*'"
                        r"|\*\*[^*]+\*\*|\*[^*\n]+\*|__[^_]+__|(?<!\w)_[^_\n]+_(?!\w)")


def nfc(texto) -> str:
    return unicodedata.normalize("NFC", texto) if isinstance(texto, str) else ""


def _es_palabra(forma: str) -> bool:
    return forma[:1].isalnum()


def fichas(texto: str) -> list[tuple[str, int, int]]:
    """[(forma, inicio, fin)]: palabras sin mayúsculas y cada signo, sobre el texto en NFC."""
    return [(m.group().lower(), m.start(), m.end()) for m in _FICHA.finditer(nfc(texto))]


def _seguidas(texto: str) -> list[str]:
    return [f for f, _, _ in fichas(texto) if f not in ADORNOS]


def _lugar(formas: list[str], aguja: list[str]) -> int:
    for i in range(len(formas) - len(aguja) + 1):
        if formas[i:i + len(aguja)] == aguja:
            return i
    return -1


# --- Qué se busca de cada punto --------------------------------------------------------------------------------

def _con_vecinas(trabajo: dict, punto: dict) -> tuple[list[str], list[str]]:
    """Lo escrito y lo corregido, con la ficha vecina de cada lado tomada de su texto (si el lugar calza)."""
    escrito, corregido = _seguidas(punto["fragmento"]), _seguidas(punto["correccion"])
    texto, inicio, fin = nfc(trabajo["texto"]), punto["inicio"], punto["fin"]
    if not punto["fragmento"] or texto[inicio:fin] != nfc(punto["fragmento"]):
        return escrito, corregido
    antes, despues = _seguidas(texto[:inicio])[-1:], _seguidas(texto[fin:])[:1]
    return antes + escrito + despues, antes + corregido + despues


def agujas(trabajo: dict, punto: dict) -> tuple[list[list[str]], list[str]]:
    """(cambios con vecina, palabras nuevas). Un cambio con vecina lleva al menos una palabra que no cambió."""
    escrito, corregido = _con_vecinas(trabajo, punto)
    if not corregido or corregido == escrito:
        return [], []
    a = 0
    while a < min(len(escrito), len(corregido)) and escrito[a] == corregido[a]:
        a += 1
    d = 0
    while d < min(len(escrito), len(corregido)) - a and escrito[-1 - d] == corregido[-1 - d]:
        d += 1
    fin = len(corregido) - d
    cambio = corregido[a:fin]
    candidatas = [(max(0, a - 1), fin + (d > 0))]
    if any(map(_es_palabra, cambio)):
        candidatas += [(a - 1, fin)] * (a > 0) + [(a, fin + 1)] * (d > 0)
    con_vecina = []
    for desde, hasta in candidatas:
        aguja, vecinas = corregido[desde:hasta], corregido[desde:a] + corregido[fin:hasta]
        if (any(map(_es_palabra, vecinas)) and aguja not in con_vecina and _lugar(escrito, aguja) < 0):
            con_vecina.append(aguja)
    nuevas = [p for p in dict.fromkeys(cambio) if _es_palabra(p) and p not in escrito]
    return con_vecina, nuevas


# --- Dónde aparece en un texto ---------------------------------------------------------------------------------

def _seguida_en(texto: str, aguja: list[str]) -> tuple[int, int] | None:
    todas = [f for f in fichas(texto) if f[0] not in ADORNOS]
    i = _lugar([f for f, _, _ in todas], aguja)
    return (todas[i][1], todas[i + len(aguja) - 1][2]) if i >= 0 else None


def _trozos_en(texto: str, palabra: str, desde_dos: bool) -> tuple[int, int] | None:
    """Palabras seguidas, con solo separadores entre ellas, que juntas dan `palabra` (con su tilde)."""
    texto, palabras = nfc(texto), [f for f in fichas(texto) if _es_palabra(f[0])]
    for i, (forma, inicio, fin) in enumerate(palabras):
        junta, j = forma, i
        while palabra.startswith(junta) and junta != palabra and j + 1 < len(palabras):
            if not SEPARADORES.fullmatch(texto[palabras[j][2]:palabras[j + 1][1]]):
                break
            j += 1
            junta += palabras[j][0]
        if junta == palabra and (j > i or not desde_dos):
            return inicio, palabras[j][2]
    return None


def _destacada_en(texto: str, palabra: str) -> tuple[int, int] | None:
    texto = nfc(texto)
    zonas = [(m.start(), m.end()) for m in _DESTACADO.finditer(texto)]
    for m in _FICHA.finditer(texto):
        if m.group().lower() != palabra:
            continue
        mayuscula_dentro = any(c.isupper() for c in m.group()[1:])
        if mayuscula_dentro or any(a <= m.start() and m.end() <= b for a, b in zonas):
            return m.start(), m.end()
    return _trozos_en(texto, palabra, desde_dos=True)


def _ya_escrita(escritos: list[str], aguja: list[str] | None = None, palabra: str = "") -> bool:
    if aguja is not None:
        return any(_seguida_en(e, aguja) for e in escritos)
    return any(_trozos_en(e, palabra, desde_dos=False) for e in escritos)


# --- La búsqueda -----------------------------------------------------------------------------------------------

def pendientes(mesa: dict) -> list[tuple[dict, dict]]:
    """(trabajo, punto) de cada punto sin resolver: primero el trabajo abierto, luego la pausa, del más reciente."""
    trabajos = [mesa["abierto"]] * (mesa["abierto"] is not None) + mesa["pausa"][::-1]
    return [(t, p) for t in trabajos for p in t["puntos"] if p["estado"] in M.ABIERTOS]


def escritos(escrito, mesa: dict) -> list[str]:
    """Los mensajes del alumno en el chat, sin el texto de sus trabajos (ahí está el error, no la corrección)."""
    textos = [escrito] if isinstance(escrito, str) else [e for e in (escrito or []) if isinstance(e, str)]
    trabajos = [mesa["abierto"]] * (mesa["abierto"] is not None) + mesa["pausa"]
    quitar = sorted({nfc(t["texto"]) for t in trabajos if t["texto"].strip()}, key=len, reverse=True)
    limpios = []
    for texto in map(nfc, textos):
        for trabajo in quitar:
            texto = texto.replace(trabajo, "\n")
        limpios.append(texto)
    return limpios


def encontrar(respuesta: str, pend: list, escritos_: list[str]) -> dict | None:
    """{"revela": True, "parte", "punto", "trabajo"} con lo primero que revela, o None."""
    texto = nfc(respuesta)
    for trabajo, punto in pend:
        con_vecina, nuevas = agujas(trabajo, punto)
        lugar = next((s for a in con_vecina if not _ya_escrita(escritos_, aguja=a)
                      for s in [_seguida_en(texto, a)] if s), None)
        lugar = lugar or next((s for p in nuevas if not _ya_escrita(escritos_, palabra=p)
                               for s in [_destacada_en(texto, p)] if s), None)
        if lugar:
            return {"revela": True, "parte": texto[lugar[0]:lugar[1]], "punto": punto["n"], "trabajo": trabajo["id"]}
    return None
