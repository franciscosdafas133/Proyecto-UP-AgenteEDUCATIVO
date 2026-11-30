#!/usr/bin/env python3
"""El informe cuenta acierto solo si la respuesta corta contiene la cita del material."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
RESP = ROOT / "extraido" / "lectura" / "respuestas.json"
OUT = ROOT / "informe-lectura-qa.md"


def main() -> None:
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    answers = json.loads(RESP.read_text(encoding="utf-8"))["items"]
    text = OUT.read_text(encoding="utf-8")
    supported = [row for row in questions if not row["sin_soporte"]]
    hits = sum(1 for row in supported if row["cita"].casefold() in answers[row["id"]]["respuesta"].casefold())
    assert "aciertos" in text
    assert "sin soporte" in text
    assert f"{hits}/{len(supported)}" in text
    for row in questions:
        if row["sin_soporte"]:
            assert row["id"] in text
    print(f"informe de lectura {hits}/{len(supported)}")


if __name__ == "__main__":
    main()
