#!/usr/bin/env python3
"""La marca de acierto sigue el F1 normalizado, no la subcadena literal."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from metricas_eval import acierto_respuesta, f1_normalizado

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
RESP = ROOT / "extraido" / "lectura" / "respuestas.json"
OUT = ROOT / "extraido" / "lectura" / "aciertos.json"
UMBRAL = 0.5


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
        esperado = f1_normalizado(row["cita"], answers[row["id"]]["respuesta"])
        assert item["sin_soporte"] is False
        assert abs(item["f1"] - round(esperado, 4)) < 1e-9
        assert item["acierto"] is (
            acierto_respuesta(row["cita"], answers[row["id"]]["respuesta"])
            or bool(item.get("juez") and item["juez"].get("acierto"))
        )
    print(f"marcas {len(data)}")


if __name__ == "__main__":
    main()
