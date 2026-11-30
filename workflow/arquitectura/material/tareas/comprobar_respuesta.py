#!/usr/bin/env python3
"""La respuesta corta es el corte en Respuesta:, o el texto crudo si no hay etiqueta."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "extraido" / "lectura" / "lectura-cruda.json"
OUT = ROOT / "extraido" / "lectura" / "respuestas.json"


def main() -> None:
    raw = json.loads(RAW.read_text(encoding="utf-8"))["items"]
    data = json.loads(OUT.read_text(encoding="utf-8"))
    assert data["split"] == "Respuesta:"
    assert set(data["items"]) == set(raw)
    for qid, source in raw.items():
        text = source["raw"]
        item = data["items"][qid]
        if "Respuesta:" in text:
            assert item["respuesta"] == text.split("Respuesta:", 1)[1].strip()
            assert item["sin_etiqueta"] is False
        else:
            assert item["respuesta"] == text
            assert item["sin_etiqueta"] is True
    print(f"respuestas cortas {len(data['items'])}")


if __name__ == "__main__":
    main()
