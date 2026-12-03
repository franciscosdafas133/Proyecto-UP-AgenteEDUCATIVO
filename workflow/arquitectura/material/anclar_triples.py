#!/usr/bin/env python3
"""Comprueba que cada triple aparece en el texto de su pasaje."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXTRA = ROOT / "extraido"


def anclado(triple: list, texto: str) -> bool:
    base = texto.casefold()
    return str(triple[0]).casefold() in base and str(triple[2]).casefold() in base


def main() -> None:
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)["text"]
        for ln in (EXTRA / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    items = json.loads((EXTRA / "openie-corpus.json").read_text(encoding="utf-8"))["items"]
    total = 0
    sueltos = 0
    for item in items:
        if not item.get("ok"):
            continue
        texto = corpus.get(item["id"], "")
        for tri in item.get("triples") or []:
            if not (isinstance(tri, list) and len(tri) >= 3):
                continue
            total += 1
            sueltos += int(not anclado(tri, texto))
    salida = {
        "total": total,
        "sin_anclaje": sueltos,
        "porcentaje": round(100 * sueltos / total, 2) if total else 0,
        "ad2": "El corpus se extrajo sin el ejemplo few-shot. El prompt de openie_lote.py ya lo incluye para la próxima indexación.",
    }
    (EXTRA / "eval" / "anclaje-triples.json").write_text(
        json.dumps(salida, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"sin anclaje {sueltos}/{total}")


if __name__ == "__main__":
    main()
