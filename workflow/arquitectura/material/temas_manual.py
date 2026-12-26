#!/usr/bin/env python3
"""Índice de temas del manual para la llamada 1 (entender). Sin modelo y sin red.

Sale de dos fuentes del propio proyecto:
- los temas y sus páginas (ejercicios.TEMAS, que sigue el CONTENIDO de la página 3 del manual);
- los subtítulos de cada tema («I. DEFINICIÓN», «IV. TILDE DIACRÍTICA»), leídos de extraido/paginas.jsonl.

    python3 temas_manual.py    # escribe extraido/temas-manual.json y lo muestra como lo ve el modelo
"""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SALIDA = ROOT / "extraido" / "temas-manual.json"
_SUBTITULO = re.compile(
    r"\b[IVX]{1,4}\.\s+([A-ZÁÉÍÓÚÑÜ][A-ZÁÉÍÓÚÑÜ0-9 ,;:()/«»\-]{3,90}?)(?=\s{2,}|\s+[A-ZÁÉÍÓÚÑÜ][a-záéíóúñü]|$)"
)
# Primera página de ejercicios de un tema: el título EJERCICIOS o una consigna numerada («II. Reconozca…»).
# Verbos con que empieza la consigna de un ejercicio del manual (también los usa respaldo.py: una consigna no es una regla).
VERBOS_CONSIGNA = (
    "Analice|Reconozca|Añada|Identifique|Complete|Redacte|Escriba|Corrija|Subraye|Indique|Transforme|Convierta|Señale|"
    "Clasifique|Separe|Coloque|Lea|Responda|Explique|Elabore|Marque|Determine|Reemplace|Sustituya|Utilice|Use|Construya|"
    "Ordene|Relacione|Emplee|Escoja|Elija|Encierre|Divida|Justifique|Precise|Mencione|Defina|Reescriba|Puntúe"
)
# T11: la consigna puede ir tras un título corto («I. Corrección. Añada b o v…», capítulo de letras, pp. 127-130).
_TITULO = r"(?:[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+\.\s+)?"
_EJERCICIO = re.compile(
    rf"EJERCICIO|\b[IVX]{{1,4}}\.\s+{_TITULO}(?:En (?:las|los|el|la) siguientes?\b|(?:{VERBOS_CONSIGNA})\b)"
)
# Un texto que empieza como consigna («Añada b o v a…», «II. Corrija…»).
CONSIGNA = re.compile(rf"^\W*(?:[IVX]{{1,4}}\.\s+)?{_TITULO}(?:{VERBOS_CONSIGNA})\b")
# Del CONTENIDO del manual: las lecturas del anexo «Textos» no están en ejercicios.TEMAS.
_EXTRA = [{"id": "textos", "nombre": "Textos (lecturas del anexo)", "bloque": "Texto", "desde": 134, "hasta": 156}]


def construir() -> list[dict]:
    from ejercicios import TEMAS

    paginas = {}
    for linea in (ROOT / "extraido" / "paginas.jsonl").read_text(encoding="utf-8").splitlines():
        if linea.strip():
            fila = json.loads(linea)
            paginas[int(fila["page"])] = fila.get("text") or ""
    salida = []
    temas = [*TEMAS.values(), *_EXTRA]
    for tema in sorted(temas, key=lambda t: t["desde"]):
        subtemas: dict[str, int] = {}  # subtítulo → página donde aparece por primera vez (la de teoría)
        for pagina in range(tema["desde"], tema["hasta"] + 1):
            for hallado in _SUBTITULO.finditer(paginas.get(pagina, "")):
                texto = " ".join(hallado.group(1).split()).strip(" ,;:").capitalize()
                if len(texto) > 3 and texto not in subtemas:
                    subtemas[texto] = pagina
        secciones = [{"id": f"{tema['id']}:{_slug(s)}", "nombre": s, "pagina": pag} for s, pag in list(subtemas.items())[:14]]
        if not secciones:
            secciones = [{"id": tema["id"], "nombre": tema["nombre"], "pagina": tema["desde"]}]
        # El manual pone en cada tema la teoría primero y luego los ejercicios.
        if tema["id"] == "repaso":
            tipos = {pag: "repaso" for pag in range(tema["desde"], tema["hasta"] + 1)}
        elif tema["id"] == "textos":
            tipos = {pag: "lectura" for pag in range(tema["desde"], tema["hasta"] + 1)}
        else:
            primera = next((pag for pag in range(tema["desde"], tema["hasta"] + 1) if _EJERCICIO.search(paginas.get(pag, ""))), None)
            tipos = {pag: "ejercicio" if primera is not None and pag >= primera else "teoria"
                     for pag in range(tema["desde"], tema["hasta"] + 1)}
        salida.append({"id": tema["id"], "tema": tema["nombre"], "bloque": tema.get("bloque", ""),
                       "paginas": [tema["desde"], tema["hasta"]], "secciones": secciones,
                       "tipos": {str(pag): tipo for pag, tipo in tipos.items()}})
    return salida


def paginas() -> dict[int, dict]:
    """página → {tema (id), tipo: teoria | ejercicio | repaso | lectura}."""
    return {int(pag): {"tema": t["id"], "tipo": tipo} for t in _temas() for pag, tipo in t.get("tipos", {}).items()}


def _slug(texto: str) -> str:
    plano = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", plano).strip("-")[:40]


@lru_cache(maxsize=1)
def _temas() -> list[dict]:
    return json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.is_file() else construir()


def secciones() -> dict[str, dict]:
    """id de sección → {nombre, pagina (la de teoría), tema}."""
    return {s["id"]: {**s, "tema": t["tema"]} for t in _temas() for s in t["secciones"]}


# TASK-64: temas en los que se pueden buscar errores de un texto. Las lecturas y el repaso no son reglas.
NO_REVISABLES = ("textos", "repaso")
# La estructura del párrafo no es un error de un fragmento: la revisa la rúbrica (revision_manual.py).
SIN_FRAGMENTO = ("estructura",)


def tema(id_tema: str) -> dict | None:
    """id del tema → {id, tema (nombre), paginas [desde, hasta], tipos, ...}."""
    return next((t for t in _temas() if t["id"] == id_tema), None)


def temas_revisables() -> list[str]:
    return [t["id"] for t in _temas() if t["id"] not in NO_REVISABLES]


def temas_detectables() -> list[str]:
    """Los temas a los que se asigna un error de un fragmento del texto."""
    return [t for t in temas_revisables() if t not in SIN_FRAGMENTO]


def texto_temas_revision(ids=None) -> str:
    return "; ".join(f"{t['id']} = {t['tema']}" for t in _temas() if t["id"] in (ids or temas_revisables()))


@lru_cache(maxsize=1)
def texto_para_modelo() -> str:
    """El índice como lo lee la llamada 1. Es fijo: va al principio del pedido y el proveedor lo cachea."""
    lineas = []
    for tema in _temas():
        lineas.append(f"- {tema['tema']} (págs. {tema['paginas'][0]}–{tema['paginas'][1]})")
        lineas += [f"    [{s['id']}] {s['nombre']}" for s in tema["secciones"]]
    return "\n".join(lineas)


if __name__ == "__main__":
    SALIDA.write_text(json.dumps(construir(), ensure_ascii=False, indent=1), encoding="utf-8")
    _temas.cache_clear()
    texto_para_modelo.cache_clear()
    print(texto_para_modelo())
