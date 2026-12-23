"""T75: una cita «(p. N)» solo respalda lo que esa página trae (sin LLM).

PLUMA marca con [P#] lo que dice sacar de cada pasaje y el cierre lo convierte en «(p. N)». El modelo puede
pegar la marca a una oración que escribió él. Antes de mostrar la respuesta, cada frase entre comillas (de
MIN_PALABRAS palabras o más) que va antes de una cita se busca en los pasajes enviados de esa página y en lo que
escribió el alumno. Si no está, se quita la cita: el texto queda, pero el manual ya no lo respalda.
"""
from __future__ import annotations

import re
import unicodedata

MIN_PALABRAS = 4   # las comillas cortas nombran conceptos («gerundio», «nosotros»), no citan el manual
# Sin «[ \t]*» al comienzo (CodeQL, ReDoS polinómico): los espacios antes de una cita quitada se borran en el código.
_CITA = re.compile(r"\((p\.\s*\d{1,4}(?:\s*(?:,|y)\s*p\.\s*\d{1,4})*)\)")
_COMILLAS = re.compile(r"«([^«»]+)»|“([^”]+)”|\"([^\"]+)\"")


def plano(texto: str) -> str:
    """Minúsculas, sin tildes ni signos; la barra del manual que marca sílabas (tic|tacs) se une."""
    sin = "".join(c for c in unicodedata.normalize("NFD", str(texto or "").replace("|", "").casefold())
                  if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[^\W_]+", sin))


def frase_citada(tramo: str) -> str:
    """La oración a la que va pegada una cita: desde el fin de la oración anterior (o del párrafo) hasta la cita.
    Si la cita va después del punto («… es correcto. (p. 72)»), es la oración que termina en ese punto."""
    tramo = tramo[tramo.rfind("\n") + 1:].rstrip()
    sin_final = tramo.rstrip(".!?:; ")
    cortes = [m.end() for m in re.finditer(r"[.!?](?:»|\))?\s+", sin_final)]
    return sin_final[cortes[-1]:] if cortes else sin_final


def _respaldada(frase: str, fuentes: list[str]) -> bool:
    for trozo in re.split(r"…|\.\.\.", frase):
        p = plano(trozo)
        if len(p.split()) >= MIN_PALABRAS and not any(p in f for f in fuentes):
            return False
    return True


def quitar_sin_respaldo(cuerpo: str, usados: list[dict], del_alumno: list[str]) -> tuple[str, list[str]]:
    """(cuerpo sin las citas que no se sostienen, frases a las que se les quitó la cita).

    Se repite hasta que no quede nada que quitar: al quitar una cita, la siguiente del mismo párrafo pasa a quedar
    detrás de la frase sin respaldo (prueba real del 23/12, E11 y E17), y también tiene que sostenerla.
    """
    quitadas: list[str] = []
    while True:
        cuerpo, nuevas = _una_pasada(cuerpo, usados, del_alumno)
        if not nuevas:
            return cuerpo, quitadas
        quitadas += nuevas


def _una_pasada(cuerpo: str, usados: list[dict], del_alumno: list[str]) -> tuple[str, list[str]]:
    if not cuerpo or "(p." not in cuerpo:
        return cuerpo, []
    por_pagina: dict[int, list[str]] = {}
    for p in usados or []:
        if str(p.get("page", "")).isdigit():
            por_pagina.setdefault(int(p["page"]), []).append(plano(p.get("text", "")))
    alumno = [plano(t) for t in del_alumno or []]
    partes, quitadas, desde = [], [], 0
    for m in _CITA.finditer(cuerpo):
        tramo = cuerpo[desde:m.start()]
        partes.append(tramo)
        tramo = frase_citada(tramo)                     # lo que respalda la cita: su oración
        paginas = [int(x) for x in re.findall(r"\d+", m.group(1))]
        fuentes = [t for n in paginas for t in por_pagina.get(n, [])] + alumno
        malas = [next(g for g in q.groups() if g) for q in _COMILLAS.finditer(tramo)]
        malas = [f for f in malas if not _respaldada(f, fuentes)]
        if malas:
            quitadas += malas
            partes[-1] = partes[-1].rstrip(" \t")
        else:
            partes.append(m.group(0))
        desde = m.end()
    partes.append(cuerpo[desde:])
    return "".join(partes), quitadas
