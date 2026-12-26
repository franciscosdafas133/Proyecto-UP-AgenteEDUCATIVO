#!/usr/bin/env python3
"""Pasa los solucionarios (.docx) a texto, conservando las marcas con que se indica la respuesta.

    python extraer_solucionarios.py [carpeta]      # por defecto ../../../Solucionarios

Los solucionarios son material del curso: viven solo en local (Solucionarios/ está en .gitignore).
La salida va a Solucionarios/_texto/, también fuera de git.

Marcas (se combinan): ⟦c:…⟧ color de letra, ⟦h:…⟧ resaltado, ⟦u:…⟧ subrayado, ⟦x:…⟧ tachado.
Ejemplo: ⟦cu:Dorotea⟧ es texto en color y subrayado. Las tablas salen fila por fila con « | »
y el contenido de las cajas de texto, como [caja: …].
"""

from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
N = {"w": W, "mc": MC}
REPO = Path(__file__).resolve().parents[3]


def q(tag: str) -> str:
    pre, nombre = tag.split(":")
    return f"{{{N[pre]}}}{nombre}"


# Un resaltado blanco (o casi) no se ve en la página: Word lo deja al pegar texto y no es una respuesta.
RESALTADO_INVISIBLE = {"none", "white"}


def sombra_visible(relleno: str) -> bool:
    relleno = relleno.lower()
    if relleno in ("auto", "000000") or not re.fullmatch(r"[0-9a-f]{6}", relleno):
        return False
    return any(int(relleno[i:i + 2], 16) < 0xF5 for i in (0, 2, 4))


def marcas(run) -> str:
    rpr = run.find("w:rPr", N)
    if rpr is None:
        return ""
    salida = ""
    color = rpr.find("w:color", N)
    if color is not None and color.get(q("w:val"), "auto").lower() not in ("auto", "000000"):
        salida += "c"
    resaltado = rpr.find("w:highlight", N)
    sombra = rpr.find("w:shd", N)
    color_resaltado = resaltado.get(q("w:val")) if resaltado is not None else None
    if color_resaltado and color_resaltado not in RESALTADO_INVISIBLE:
        salida += "h"
    elif not color_resaltado and sombra is not None and sombra_visible(sombra.get(q("w:fill"), "auto")):
        salida += "h"
    sub = rpr.find("w:u", N)
    if sub is not None and sub.get(q("w:val"), "single") != "none":
        salida += "u"
    for tag in ("w:strike", "w:dstrike"):
        tachado = rpr.find(tag, N)
        if tachado is not None and tachado.get(q("w:val"), "true") not in ("false", "0"):
            salida += "x"
            break
    return salida


def texto_run(run) -> str:
    partes = []
    for nodo in run:
        if nodo.tag == q("w:t"):
            partes.append(nodo.text or "")
        elif nodo.tag == q("w:tab"):
            partes.append("\t")
        elif nodo.tag in (q("w:br"), q("w:cr")):
            partes.append("\n")
    return "".join(partes)


def parrafo(p) -> str:
    trozos: list[tuple[str, str]] = []
    cajas = []
    for run in p.iter(q("w:r")):
        # Los runs dentro de cajas de texto se escriben aparte; los de mc:Fallback duplican a mc:Choice.
        if any(a.tag == q("w:txbxContent") for a in run.iterancestors()) and run.getparent() is not None:
            dentro = next(a for a in run.iterancestors() if a.tag == q("w:txbxContent"))
            if dentro is not None and p in list(dentro.iterancestors()):
                continue
        texto = texto_run(run)
        if not texto:
            continue
        m = marcas(run) if texto.strip() else ""
        if trozos and trozos[-1][0] == m:
            trozos[-1] = (m, trozos[-1][1] + texto)
        else:
            trozos.append((m, texto))
    for caja in p.iter(q("w:txbxContent")):
        if any(a.tag == q("mc:Fallback") for a in caja.iterancestors()):
            continue
        contenido = " / ".join(t for t in (parrafo(sub) for sub in caja.findall("w:p", N)) if t.strip())
        if contenido:
            cajas.append(f"[caja: {contenido}]")
    linea = "".join(f"⟦{m}:{t}⟧" if m else t for m, t in trozos)
    return " ".join([linea, *cajas]).rstrip()


def tabla(tbl) -> list[str]:
    filas = []
    for tr in tbl.findall("w:tr", N):
        celdas = []
        for tc in tr.findall("w:tc", N):
            celdas.append(" / ".join(t for t in (parrafo(p) for p in tc.findall("w:p", N)) if t.strip()))
        filas.append("| " + " | ".join(celdas) + " |")
    return filas


def extraer(ruta: Path) -> str:
    xml = zipfile.ZipFile(ruta).read("word/document.xml")
    cuerpo = etree.fromstring(xml).find("w:body", N)
    lineas = []
    for nodo in cuerpo:
        if nodo.tag == q("w:p"):
            lineas.append(parrafo(nodo))
        elif nodo.tag == q("w:tbl"):
            lineas += tabla(nodo)
    texto = "\n".join(lineas)
    while "\n\n\n" in texto:
        texto = texto.replace("\n\n\n", "\n\n")
    return texto.strip() + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "Solucionarios"
    destino = carpeta / "_texto"
    destino.mkdir(exist_ok=True)
    for ruta in sorted(carpeta.glob("*.docx"), key=lambda r: int(r.name.split(".")[0])):
        texto = extraer(ruta)
        salida = destino / (ruta.stem + ".txt")
        salida.write_text(texto, encoding="utf-8")
        print(f"{ruta.name}: {len(texto.splitlines())} líneas, {texto.count('⟦')} marcas")


if __name__ == "__main__":
    main()
