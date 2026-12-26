"""Conversión entre página impresa del manual 2027-0 (1–152) y página del PDF (5–156)."""

from __future__ import annotations

import re

DESFASE = 4
MIN_PDF = 5
MAX_PDF = 156
MIN_IMPRESA = 1
MAX_IMPRESA = MAX_PDF - DESFASE
MAX_RANGO = 30

_MARCA_ADJUNTO = "<<<ARCHIVO ADJUNTO"
_MARCADOR = re.compile(
    r"(?<![A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9_])(?:p[aá]ginas?|hojas?|p[aá]gs?|pgs?|pp?)(?=[.:\s\u00a0])",
    re.I,
)
_NUMERO = re.compile(r"(?:n[uú]mero|n\.?[º°o]\.?|nro\.?|#)(?=[.:\s\u00a0\d])", re.I)
_DIGITOS = re.compile(r"\*{0,2}(\d+)\*{0,2}")
_RANGO = re.compile(
    r"(?:[ \t\u00a0]*[–—-][ \t\u00a0]*|[ \t\u00a0]+(?:al|a[ \t\u00a0]+la|a|hasta[ \t\u00a0]+la|hasta)[ \t\u00a0]+)"
    r"\*{0,2}(\d+)\*{0,2}",
    re.I,
)
_LISTA = re.compile(
    r"(?:,[ \t\u00a0]*|[ \t\u00a0]+(?:y|e)[ \t\u00a0]+)"
    r"(?:(?:la|las|el)[ \t\u00a0]+)?"
    r"(?:(?:p[aá]ginas?|hojas?|p[aá]gs?|pgs?|pp?)(?:\.[ \t\u00a0]*|:[ \t\u00a0]*|[ \t\u00a0]+))?"
    r"\*{0,2}(\d+)\*{0,2}",
    re.I,
)


def a_impresa(pagina_pdf: int) -> int | None:
    if isinstance(pagina_pdf, int) and not isinstance(pagina_pdf, bool) and MIN_PDF <= pagina_pdf <= MAX_PDF:
        return pagina_pdf - DESFASE
    return None


def a_pdf(pagina_impresa: int) -> int | None:
    if isinstance(pagina_impresa, int) and not isinstance(pagina_impresa, bool) and MIN_IMPRESA <= pagina_impresa <= MAX_IMPRESA:
        return pagina_impresa + DESFASE
    return None


def _saltar_sep(texto: str, pos: int) -> int:
    while pos < len(texto) and texto[pos] in " \t\u00a0":
        pos += 1
    if pos < len(texto) and texto[pos] == ":":
        pos += 1
        while pos < len(texto) and texto[pos] in " \t\u00a0":
            pos += 1
    return pos


def paginas_en_texto(texto: str) -> list[int]:
    """Devuelve, en orden y sin repetir, los números de página nombrados en el mensaje (ignora adjuntos)."""
    if not isinstance(texto, str) or not texto:
        return []
    limpio = texto.split(_MARCA_ADJUNTO, 1)[0]
    paginas: list[int] = []
    vistas: set[int] = set()

    def agregar(n: int) -> None:
        if n not in vistas:
            vistas.add(n)
            paginas.append(n)

    pos = 0
    while (m := _MARCADOR.search(limpio, pos)) is not None:
        cursor = m.end()
        if cursor < len(limpio) and limpio[cursor] == ".":
            cursor += 1
        cursor = _saltar_sep(limpio, cursor)
        if mn := _NUMERO.match(limpio, cursor):
            cursor = _saltar_sep(limpio, mn.end())
        md = _DIGITOS.match(limpio, cursor)
        if not md:
            pos = m.end()
            continue
        ultimo = int(md.group(1))
        agregar(ultimo)
        cursor = md.end()
        while cursor < len(limpio):
            if mr := _RANGO.match(limpio, cursor):
                fin = int(mr.group(1))
                if fin >= ultimo:
                    for p in range(ultimo + 1, min(fin, ultimo + MAX_RANGO) + 1):
                        agregar(p)
                    if fin > ultimo + MAX_RANGO:
                        agregar(fin)
                else:
                    agregar(fin)
                ultimo = fin
                cursor = mr.end()
            elif ml := _LISTA.match(limpio, cursor):
                ultimo = int(ml.group(1))
                agregar(ultimo)
                cursor = ml.end()
            else:
                break
        pos = cursor
    return paginas
