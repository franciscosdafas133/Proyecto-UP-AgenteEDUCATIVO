"""Páginas que nombra el alumno: del número impreso en el manual 2027-0 (1–152) al del PDF (5–156)."""

from __future__ import annotations

import re
import unicodedata

DESFASE = 4
MAX_IMPRESA = 152
MAX_RANGO = 30

# Se buscan en minúsculas y sin tildes. Los espacios los avanza `_saltar`, no los patrones (ReDoS).
_MARCADOR = re.compile(r"(?<!\w)(?:(?:pa[gj]inas?|pags?|hojas?)(?![^\W\d])|(?:pgs?|pp?)(?!\w))")
_ABREVIA_NUMERO = re.compile(r"n(?:umero|um|ro)?(?:\.?[º°]|\.o)?(?![^\W\d])|#")
_DE = re.compile(r"de(?:l|sde)?(?!\w)")
_ARTICULO = re.compile(r"la(?!\w)")
_RANGO = re.compile(r"[–—-]|(?:al?|hasta)(?!\w)")
_LISTA = re.compile(r"[,/]|[yeou](?!\w)")
_DIGITOS = re.compile(r"[0-9]+")
_PALABRA = re.compile(r"[^\W\d]+")
_FIN_FRASE = re.compile(r"[.,;:?!\n]")

_TEXTOS = {"ensayo", "informe", "tesis", "novela", "cuento", "revista", "diccionario", "monografia", "cuaderno", "archivo", "foto",
           "word", "redaccion", "trabajo"}
_LIBROS = {"libro", "manual", "texto", "documento", "pdf"}
_DEL_CURSO = {"manual", "material", "libro", "curso", "clase", "guia", "lenguaje", "propedeutico", "ejercicios", "universidad",
              "profesora", "profesor"}
_SUYOS = {"mi", "mis", "tu", "tus", "su", "sus", "otro", "otra", "un", "una"}
_ARTICULOS = {"el", "la", "los", "las", "este", "esta", "ese", "esa"}


def a_pdf(pagina_impresa: int) -> int | None:
    return pagina_impresa + DESFASE if 1 <= pagina_impresa <= MAX_IMPRESA else None


def _saltar(texto: str, pos: int, extra: str = "") -> int:
    while pos < len(texto) and texto[pos] in " \t\u00a0*" + extra:
        pos += 1
    return pos


def _numero(texto: str, pos: int) -> tuple[int, int] | None:
    """(número, posición final) de «11», «la 11» o «**11**»."""
    pos = _saltar(texto, pos)
    if m := _ARTICULO.match(texto, pos):
        pos = _saltar(texto, m.end())
    m = _DIGITOS.match(texto, pos)
    return (int(m.group()[:6]), _saltar(texto, m.end())) if m else None


def _cuenta(texto: str, pos: int) -> bool:
    """El número cuenta cosas: le sigue un plural («3 ejercicios»)."""
    m = _PALABRA.match(texto, pos)
    return bool(m) and len(m.group()) > 3 and m.group().endswith("s")


def _es_ajeno(palabras: list[str]) -> bool:
    """«mi ensayo», «el informe», «mi libro de física». «El libro» y «el manual» a secas son el manual."""
    suyo = palabras[:1] and palabras[0] in _SUYOS
    if palabras and (suyo or palabras[0] in _ARTICULOS):
        palabras = palabras[1:]
    if not palabras:
        return False
    if palabras[0] in _LIBROS and palabras[1:2] and palabras[1] in ("de", "del", "sobre"):
        tema = [p for p in palabras[2:] if p not in _ARTICULOS]
        return bool(tema) and tema[0] not in _DEL_CURSO
    return palabras[0] in _TEXTOS or bool(suyo) and palabras[0] not in _DEL_CURSO


def _de_otro_texto(texto: str, inicio: int, fin: int) -> bool:
    despues = _PALABRA.findall(_FIN_FRASE.split(texto[fin:fin + 80], maxsplit=1)[0])
    if despues[:1] == ["del"] and _es_ajeno(["el", *despues[1:]]) or despues[:1] == ["de"] and _es_ajeno(despues[1:]):
        return True
    # «En mi ensayo, en la página 3»: el texto va justo antes.
    antes = _PALABRA.findall(texto[max(0, inicio - 60):inicio])
    while antes and antes[-1] in ("en", "la", "las"):
        antes.pop()
    return len(antes) > 2 and antes[-3] in ("en", "de") and antes[-2] in _SUYOS and _es_ajeno(antes[-2:])


def _leer(texto: str, m: re.Match) -> tuple[list[int], int]:
    """Los números que siguen a «página» y dónde terminan."""
    plural = m.group().endswith("s") or m.group() == "pp"
    pos = _saltar(texto, m.end(), ".:(")
    if n := _ABREVIA_NUMERO.match(texto, pos):
        pos = _saltar(texto, n.end(), ".:")
    solo_rango = False  # «páginas del 10 al 12» sí; «página de 3 párrafos» no
    if de := _DE.match(texto, pos):
        pos = _saltar(texto, de.end())
        solo_rango = not _ARTICULO.match(texto, pos)
    leido = _numero(texto, pos)
    # «2 páginas 10 ejercicios»: ninguno de los dos números es una página.
    if not leido or plural and _cuenta(texto, leido[1]) and texto[max(0, m.start() - 9):m.start()].rstrip()[-1:].isdigit():
        return [], m.end()
    ultimo, pos = leido
    numeros, hubo_rango = [ultimo], False
    while enlace := (_RANGO.match(texto, pos) or _LISTA.match(texto, pos)):
        leido = _numero(texto, enlace.end())
        if not leido or not plural and _cuenta(texto, leido[1]):
            break
        n, pos = leido
        if _RANGO.match(enlace.group()):
            hubo_rango = True
            numeros.extend(range(ultimo + 1, min(n, ultimo + MAX_RANGO)))
        numeros.append(n)
        ultimo = n
    return ([] if solo_rango and not hubo_rango else numeros), pos


def paginas_en_texto(texto: str) -> list[int]:
    """Las páginas del manual que nombra el mensaje, en orden y sin repetir. No lee los adjuntos."""
    texto = unicodedata.normalize("NFD", texto.split("<<<ARCHIVO ADJUNTO", 1)[0].lower())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    paginas: dict[int, None] = {}
    for m in _MARCADOR.finditer(texto):
        numeros, fin = _leer(texto, m)
        if numeros and not _de_otro_texto(texto, m.start(), fin):
            paginas.update(dict.fromkeys(numeros))
    return list(paginas)
