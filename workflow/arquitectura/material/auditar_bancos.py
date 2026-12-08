#!/usr/bin/env python3
"""Aplica a los bancos guardados las mismas comprobaciones que se exigen al generarlos.

    python auditar_bancos.py                      # todos los bancos del curso
    python auditar_bancos.py correo adverbio      # solo esos

Por cada ítem: forma del ítem, que no revele la idea antes del nivel 3, que la forma correcta
no venga mezclada con su porqué (E8), que la opción correcta responda todas las partes (E6)
y que la frase del nivel 3 esté literal en los pasajes del tema. Sale con 1 si hay violaciones.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import socratico

ROOT = Path(__file__).resolve().parent
CURSO = ROOT.parents[2] / "chat-ia" / "lib" / "curso.json"


def items(banco: dict):
    for n, caso in enumerate(banco.get("casos") or [], start=1):
        for fase in ("principal", "comprobacion"):
            yield f"caso {n} {fase}", caso.get(fase)
    yield "cierre", banco.get("cierre")


def auditar(banco: dict, fuentes: list[dict]) -> list[str]:
    violaciones = []
    if not socratico.banco_valido(banco):
        return ["el banco no tiene la forma esperada"]
    textos = [socratico.normalizar(f["text"]) for f in fuentes]
    for donde, item in items(banco):
        if not isinstance(item, dict):
            violaciones.append(f"{donde}: falta el ítem")
            continue
        try:
            motivos = socratico.problemas_item(item, con_pistas=donde != "cierre")
        except (KeyError, TypeError) as exc:
            violaciones.append(f"{donde}: ítem incompleto ({exc})")
            continue
        frase = socratico.normalizar(item.get("frase") or "")
        if fuentes and not any(frase and frase in t for t in textos):
            motivos.append("la frase del nivel 3 no está literal en los pasajes del tema")
        violaciones += [f"{donde}: {m}" for m in motivos]
    return violaciones


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("temas", nargs="*")
    parser.add_argument("--curso", default=str(CURSO))
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    curso = json.loads(Path(args.curso).read_text(encoding="utf-8"))
    corpus = {
        fila["id"]: fila
        for fila in map(json.loads, (ROOT / "extraido" / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines())
    }
    total = 0
    revisados = 0
    for tema in curso["temas"]:
        if args.temas and tema["id"] not in args.temas:
            continue
        ruta = socratico.BANCOS / curso["id"] / f"{tema['id']}.json"
        if not ruta.is_file():
            print(f"{tema['id']}: sin banco")
            total += 1
            continue
        banco = json.loads(ruta.read_text(encoding="utf-8"))
        # Sin recortar: la frase pudo salir de cualquier parte de las páginas del tema.
        fuentes = socratico.pasajes_tema(corpus, int(tema["desde"]), int(tema["hasta"]), tope=10**9)
        violaciones = auditar(banco, fuentes)
        revisados += 1
        total += len(violaciones)
        estado = (banco.get("revision") or {}).get("estado", "?")
        print(f"{tema['id']}: {len(violaciones)} violaciones ({estado})")
        for v in violaciones:
            print(f"  - {v}")
    print(f"bancos {revisados} · violaciones {total}")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
