#!/usr/bin/env python3
"""Cuenta cuántas preguntas recuperan al menos un pasaje de soporte."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PREG = ROOT / "extraido" / "preguntas.jsonl"
REC = ROOT / "extraido" / "recuperacion.json"
OUT = ROOT / "informe-recuperacion.md"


def main() -> None:
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    got = json.loads(REC.read_text(encoding="utf-8"))["items"]
    lines = [
        "# Recuperación",
        "",
        "Cada pasaje devuelto trae su página y su `source_id`. Esa es la trazabilidad.",
        "",
        "| Pregunta | Soporte esperado | Pasajes devueltos | Acierto |",
        "|---|---|---|---|",
    ]
    hits = 0
    graded = 0
    for row in questions:
        returned = got[row["id"]]["pasajes"]
        ids = [item["passage_id"] for item in returned]
        pages = ", ".join(f"p.{item['page']} `{item['source_id']}`" for item in returned)
        if row["sin_soporte"]:
            lines.append(f"| {row['id']} | sin soporte | {pages} | sin soporte |")
            continue
        graded += 1
        ok = any(sid in ids for sid in row["soporte"])
        hits += int(ok)
        lines.append(
            f"| {row['id']} | {', '.join(row['soporte'])} | {pages} | {'sí' if ok else 'no'} |"
        )
    lines += [
        "",
        f"Aciertos: **{hits}/{graded}** preguntas con al menos un pasaje de soporte entre los 5 devueltos. Los aciertos se cuentan solo sobre las preguntas que sí tienen soporte.",
        "",
        "La pregunta sin soporte no tiene pasaje esperado. Los pasajes devueltos existen en el corpus; no se presentan como respuesta del material.",
        "",
    ]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"aciertos {hits}/{graded}")


if __name__ == "__main__":
    main()
