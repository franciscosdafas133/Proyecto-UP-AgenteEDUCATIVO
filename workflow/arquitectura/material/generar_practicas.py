#!/usr/bin/env python3
"""Pregenera los bancos de la práctica socrática: uno por tema del curso.

    python generar_practicas.py                  # todos los temas que aún no tienen banco
    python generar_practicas.py sujeto coma      # solo esos (los rehace)
    python generar_practicas.py --curso ruta/a/curso.json

Escribe practicas/<curso>/<tema>.json con "revision": "borrador". El docente lo revisa
(preguntas, errores frecuentes, frase del material) y cambia a "aprobado". El servidor
usa estos archivos antes que generar en vivo, así el alumno no espera ~50 s.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

import socratico

ROOT = Path(__file__).resolve().parent
CURSO = ROOT.parents[2] / "chat-ia" / "lib" / "curso.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("temas", nargs="*")
    parser.add_argument("--curso", default=str(CURSO))
    parser.add_argument("--hilos", type=int, default=4)
    args = parser.parse_args()

    curso = json.loads(Path(args.curso).read_text(encoding="utf-8"))
    destino = socratico.BANCOS / curso["id"]
    destino.mkdir(parents=True, exist_ok=True)
    temas = [t for t in curso["temas"] if not args.temas or t["id"] in args.temas]
    if not args.temas:
        temas = [t for t in temas if not (destino / f"{t['id']}.json").is_file()]
    if not temas:
        print("Nada que generar.")
        return

    import responder_pluma as rp

    # Solo hacen falta los pasajes con su página: no se cargan los embeddings.
    corpus = {
        fila["id"]: fila
        for fila in map(json.loads, (ROOT / "extraido" / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines())
    }

    def generar_json(sistema: str, usuario: str) -> str:
        # El razonamiento cuenta dentro del tope: con 16384 el JSON del banco salía cortado (sujeto, 4/12).
        return rp.generar(None, sistema, usuario, json_mode=True, max_tokens=32768)

    def uno(tema: dict) -> tuple[str, str]:
        fuentes = socratico.pasajes_tema(corpus, int(tema["desde"]), int(tema["hasta"]))
        motivos: list[str] = []
        banco = socratico.generar_banco(tema, fuentes, generar_json, motivos)
        if banco is None:
            return tema["id"], "sin banco: " + " | ".join(motivos)
        banco["revision"] = {"estado": "borrador", "generado": date.today().isoformat(), "modelo": rp.config.MODELO_LLM}
        (destino / f"{tema['id']}.json").write_text(json.dumps(banco, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return tema["id"], f"{len(banco['casos'])} casos"

    fallidos = 0
    with ThreadPoolExecutor(max_workers=max(1, args.hilos)) as pool:
        for futuro in as_completed([pool.submit(uno, t) for t in temas]):
            try:
                tema_id, nota = futuro.result()
            except SystemExit as exc:
                fallidos += 1
                print(f"error: {exc}", file=sys.stderr)
                continue
            fallidos += nota.startswith("sin")
            print(f"{tema_id}: {nota}", flush=True)
    if fallidos:
        sys.exit(1)


if __name__ == "__main__":
    main()
