#!/usr/bin/env python3
"""Lee la alineación de siglas desde imágenes de las páginas renderizadas de los solucionarios."""

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import fitz

import ejercicios as e
import responder_pluma as pluma

ETIQUETAS = frozenset((*e.SIGLAS, *e.LIMITES, "ST/P", "OU", "OU – P", "Ap."))
PROMPT = (
    "Esta imagen muestra un fragmento de un solucionario de análisis sintáctico. "
    "Lee solo las oraciones que tengan siglas alineadas debajo o encima. La alineación "
    "visual indica a qué palabra o grupo corresponde cada sigla. No deduzcas ni inventes "
    "una sigla que no esté visible. Copia literalmente cada oración sin marcas. "
    "Por cada marca indica sigla, comienzo y fin del tramo como índices de palabra desde 0, "
    "fin incluido. En el caso de S/P o P/S devuelve la cantidad de palabras anteriores al corte. "
    "Para sujeto tácito y oración unimembre usa ST/P u OU – P como límite con posición 0. "
    'Devuelve JSON {"oraciones":[{"texto":"…","marcas":[{"sigla":"N","inicio":1,"fin":1}],'
    '"limites":[{"sigla":"S/P","posicion":2}]}]}. Si no hay análisis alineado, devuelve oraciones vacías.'
)


def recorte(pagina) -> fitz.Rect | None:
    palabras = pagina.get_text("words")
    siglas = [p for p in palabras if p[4] in ETIQUETAS]
    if len(siglas) < 2:
        return None
    rect = fitz.Rect(0, max(0, min(p[1] for p in siglas) - 34),
                     pagina.rect.width, min(pagina.rect.height, max(p[3] for p in siglas) + 34))
    return rect


def franjas(pagina, rect: fitz.Rect) -> list[fitz.Rect]:
    if rect.height < 240:
        return [rect]
    palabras = [p for p in pagina.get_text("words") if p[1] >= rect.y0 and p[3] <= rect.y1]
    bordes = []
    fin = rect.y0
    for p in sorted(palabras, key=lambda w: w[1]):
        if p[1] - fin >= 8:
            bordes.append((p[1] + fin) / 2)
        fin = max(fin, p[3])
    cortes = [rect.y0]
    for borde in bordes:
        if borde - cortes[-1] >= 155 and rect.y1 - borde >= 70:
            cortes.append(borde)
    cortes.append(rect.y1)
    return [fitz.Rect(rect.x0, a, rect.x1, b) for a, b in zip(cortes, cortes[1:])]


def alinear(imagen: bytes) -> list[dict]:
    carga = base64.b64encode(imagen).decode("ascii")
    dato = pluma.pedir({
        "systemInstruction": {"parts": [{"text": PROMPT}]},
        "contents": [{"role": "user", "parts": [{"inlineData": {"mimeType": "image/jpeg", "data": carga}}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0,
                             "maxOutputTokens": 12288, "thinkingConfig": {"thinkingLevel": "minimal"}},
    })
    candidato = dato["candidates"][0]
    if candidato.get("finishReason") != "STOP":
        raise ValueError("respuesta incompleta")
    crudo = "\n".join(p["text"] for p in candidato["content"]["parts"] if "text" in p and not p.get("thought"))
    salida = []
    for fila in e.lista_json(crudo, "oraciones"):
        if not isinstance(fila, dict) or not isinstance(fila.get("texto"), str):
            continue
        palabras = len(fila["texto"].split())
        marcas = fila.get("marcas") or []
        if not isinstance(marcas, list):
            continue
        if not all(isinstance(m, dict) and m.get("sigla") in ETIQUETAS
                   and isinstance(m.get("inicio"), int) and isinstance(m.get("fin"), int)
                   and 0 <= m["inicio"] <= m["fin"] < palabras for m in marcas):
            continue
        limites = fila.get("limites") or []
        if not isinstance(limites, list) or not all(
            isinstance(m, dict) and isinstance(m.get("posicion"), int) and (
                (m.get("sigla") in e.LIMITES and 0 < m["posicion"] < palabras)
                or (m.get("sigla") in ("ST/P", "OU – P") and m["posicion"] == 0)
            ) for m in limites
        ):
            continue
        if marcas or limites:
            salida.append(fila)
    return salida


def leer(ruta: Path, destino: Path) -> tuple[str, int]:
    salida = destino / f"{ruta.stem}.json"
    paginas = json.loads(salida.read_text(encoding="utf-8")) if salida.is_file() else {}
    with fitz.open(ruta) as documento:
        for pagina in documento:
            num = str(pagina.number + 1)
            if num in paginas:
                continue
            rect = recorte(pagina)
            if rect is None:
                continue
            lecturas = []
            try:
                for franja in franjas(pagina, rect):
                    imagen = pagina.get_pixmap(dpi=144, clip=franja, alpha=False).tobytes("jpeg", jpg_quality=84)
                    lecturas.extend(alinear(imagen))
            except (ValueError, IndexError, KeyError):
                print(f"{ruta.stem}, página {num}: lectura incompleta", flush=True)
                continue
            paginas[num] = list({e.normalizar(i["texto"]): i for i in lecturas}.values())
            salida.write_text(json.dumps(paginas, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta.stem, sum(map(len, paginas.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, default=e.ROOT.parents[2] / "Solucionarios")
    parser.add_argument("--paralelo", type=int, default=3)
    args = parser.parse_args()
    destino = args.local / "_siglas"
    destino.mkdir(exist_ok=True)
    rutas = sorted((args.local / "_paginas").glob("*.pdf"))
    if not rutas:
        parser.error("No hay solucionarios renderizados en _paginas")
    with ThreadPoolExecutor(max_workers=args.paralelo) as pool:
        futuros = [pool.submit(leer, ruta, destino) for ruta in rutas]
        for futuro in futuros:
            nombre, cantidad = futuro.result()
            print(f"{nombre}: {cantidad} oraciones", flush=True)


if __name__ == "__main__":
    main()
