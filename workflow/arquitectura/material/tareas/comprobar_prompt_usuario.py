#!/usr/bin/env python3
"""El mensaje de usuario cierra con la pregunta y con Pensamiento:."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
BLOQUES = ROOT / "extraido" / "lectura" / "bloques.json"
OUT = ROOT / "extraido" / "lectura" / "prompt-usuario.json"


def main() -> None:
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    bloques = json.loads(BLOQUES.read_text(encoding="utf-8"))["items"]
    data = json.loads(OUT.read_text(encoding="utf-8"))["items"]
    assert set(data) == {row["id"] for row in questions}
    for row in questions:
        prompt = data[row["id"]]
        assert prompt == bloques[row["id"]] + f"Pregunta: {row['pregunta']}\nPensamiento:"
        assert prompt.endswith("Pensamiento:")
    print(f"prompts {len(data)}")


if __name__ == "__main__":
    main()
