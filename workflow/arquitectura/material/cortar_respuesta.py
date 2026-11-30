#!/usr/bin/env python3
"""Parte en Respuesta:. Si la etiqueta no está, deja el texto crudo."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "extraido" / "lectura" / "lectura-cruda.json"
OUT = ROOT / "extraido" / "lectura" / "respuestas.json"


def main() -> None:
    raw = json.loads(RAW.read_text(encoding="utf-8"))["items"]
    items = {}
    for qid, source in raw.items():
        text = source["raw"]
        if "Respuesta:" in text:
            items[qid] = {"respuesta": text.split("Respuesta:", 1)[1].strip(), "sin_etiqueta": False}
        else:
            items[qid] = {"respuesta": text, "sin_etiqueta": True}
    OUT.write_text(
        json.dumps({"split": "Respuesta:", "items": items}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"cortes {len(items)}")


if __name__ == "__main__":
    main()
