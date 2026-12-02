#!/usr/bin/env python3
"""Acierto solo si la cita del material está en la respuesta corta."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
RESP = ROOT / "extraido" / "lectura" / "respuestas.json"
OUT = ROOT / "extraido" / "lectura" / "aciertos.json"


def main() -> None:
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    answers = json.loads(RESP.read_text(encoding="utf-8"))["items"]
    items = {}
    for row in questions:
        if row["sin_soporte"]:
            items[row["id"]] = {"sin_soporte": True, "acierto": False}
            continue
        hit = row["cita"].casefold() in answers[row["id"]]["respuesta"].casefold()
        items[row["id"]] = {"sin_soporte": False, "acierto": hit}
    OUT.write_text(json.dumps({"items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
    hits = sum(1 for row in items.values() if row["acierto"])
    supported = sum(1 for row in items.values() if not row["sin_soporte"])
    print(f"aciertos {hits}/{supported}")


if __name__ == "__main__":
    main()
