#!/usr/bin/env python3
"""Extrae el PDF de nivelación a una línea JSON por página. No reescribe el texto."""

import json
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
PDF = ROOT / "fuente" / "material-nivelacion-2026-1.pdf"
OUT = ROOT / "extraido" / "paginas.jsonl"


def main() -> None:
    reader = PdfReader(str(PDF))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as fh:
        for i, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            text = text.replace("\x00", "").strip()
            fh.write(
                json.dumps(
                    {"page": i, "chars": len(text), "text": text},
                    ensure_ascii=False,
                )
                + "\n"
            )
    print(f"{len(reader.pages)} paginas -> {OUT}")


if __name__ == "__main__":
    main()
