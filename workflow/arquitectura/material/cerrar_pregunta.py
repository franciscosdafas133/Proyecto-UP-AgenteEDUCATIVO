#!/usr/bin/env python3
"""Cierra el mensaje de usuario con Pregunta y Pensamiento."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
BLOQUES = ROOT / "extraido" / "lectura" / "bloques.json"
OUT = ROOT / "extraido" / "lectura" / "prompt-usuario.json"


def main() -> None:
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    bloques = json.loads(BLOQUES.read_text(encoding="utf-8"))["items"]
    items = {
        row["id"]: bloques[row["id"]] + f"Pregunta: {row['pregunta']}\nPensamiento:"
        for row in questions
    }
    OUT.write_text(json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8")
    print(f"prompts {len(items)}")


if __name__ == "__main__":
    main()
