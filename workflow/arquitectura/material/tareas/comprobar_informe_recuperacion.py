#!/usr/bin/env python3
"""El informe cuenta aciertos contra el soporte y deja aparte la pregunta sin fuente."""

from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "informe-recuperacion.md"


def main() -> None:
    text = PATH.read_text(encoding="utf-8")
    for piece in ("trazabilidad", "sin soporte", "aciertos"):
        assert piece in text
    print("informe-recuperacion.md con trazabilidad, sin soporte y aciertos")


if __name__ == "__main__":
    main()
