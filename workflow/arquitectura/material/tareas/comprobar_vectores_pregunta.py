#!/usr/bin/env python3
"""Cada pregunta tiene dos vectores de 768: uno hacia hechos y otro hacia pasajes."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "preguntas.jsonl"
VEC = ROOT / "extraido" / "vectores-pregunta.json"


def main() -> None:
    questions = [json.loads(ln)["id"] for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    data = json.loads(VEC.read_text(encoding="utf-8"))
    assert data["model"] == "gemini-embedding-001"
    assert set(data["items"]) == set(questions)
    for item in data["items"].values():
        assert len(item["hecho"]) == 768
        assert len(item["pasaje"]) == 768
    print(f"vectores de {len(questions)} preguntas, dim 768")


if __name__ == "__main__":
    main()
