#!/usr/bin/env python3
"""La marca de acierto sigue la cita, no una paráfrasis."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
RESP = ROOT / "extraido" / "lectura" / "respuestas.json"
OUT = ROOT / "extraido" / "lectura" / "aciertos.json"


def main() -> None:
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    answers = json.loads(RESP.read_text(encoding="utf-8"))["items"]
    data = json.loads(OUT.read_text(encoding="utf-8"))["items"]
    assert set(data) == {row["id"] for row in questions}
    for row in questions:
        item = data[row["id"]]
        if row["sin_soporte"]:
            assert item["sin_soporte"] is True
            assert item["acierto"] is False
            continue
        expected = row["cita"].casefold() in answers[row["id"]]["respuesta"].casefold()
        assert item["sin_soporte"] is False
        assert item["acierto"] is expected
    print(f"marcas {len(data)}")


if __name__ == "__main__":
    main()
