#!/usr/bin/env python3
"""El bloque trae Título y el texto de esos cinco pasajes, y todavía no la pregunta."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CINCO = ROOT / "extraido" / "lectura" / "pasajes-cinco.json"
CORPUS = ROOT / "extraido" / "2026-1" / "corpus-grafo.jsonl"
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
OUT = ROOT / "extraido" / "lectura" / "bloques.json"


def main() -> None:
    cinco = json.loads(CINCO.read_text(encoding="utf-8"))["items"]
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in CORPUS.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    data = json.loads(OUT.read_text(encoding="utf-8"))["items"]
    assert set(data) == set(cinco)
    for row in questions:
        block = data[row["id"]]
        assert block.count("Título:") == 5
        assert "Pregunta:" not in block
        assert "Pensamiento:" not in block
        expected = []
        for pid in cinco[row["id"]]:
            src = corpus[pid]
            expected.append(f"Título: {src['title']}\n{src['text']}\n\n")
        assert block == "".join(expected)
    print(f"bloques {len(data)}")


if __name__ == "__main__":
    main()
