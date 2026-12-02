#!/usr/bin/env python3
"""Informe: la respuesta corta contra la cita leída del material."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
RESP = ROOT / "extraido" / "lectura" / "respuestas.json"
ACIERTOS = ROOT / "extraido" / "lectura" / "aciertos.json"
CORPUS = ROOT / "extraido" / "corpus-grafo.jsonl"
CINCO = ROOT / "extraido" / "lectura" / "pasajes-cinco.json"
OUT = ROOT / "informe-lectura-qa.md"


def main() -> None:
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    answers = json.loads(RESP.read_text(encoding="utf-8"))["items"]
    marks = json.loads(ACIERTOS.read_text(encoding="utf-8"))["items"]
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in CORPUS.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    cinco = json.loads(CINCO.read_text(encoding="utf-8"))["items"]
    supported = [row for row in questions if not row["sin_soporte"]]
    hits = sum(1 for row in supported if marks[row["id"]]["acierto"])
    lines = [
        "# Lectura: respuesta corta",
        "",
        "El modelo leyó los cinco pasajes recuperados y la respuesta es el texto que queda después de `Respuesta:`. Hay acierto cuando esa frase contiene la cita del material.",
        "",
        "| Id | Pregunta | Respuesta corta | Cita | Acierto |",
        "|---|---|---|---|---|",
    ]
    for row in questions:
        qid = row["id"]
        respuesta = answers[qid]["respuesta"].replace("\n", " ").replace("|", "/")
        if row["sin_soporte"]:
            lines.append(f"| {qid} | {row['pregunta']} | {respuesta} | sin soporte | sin soporte |")
            continue
        marca = "sí" if marks[qid]["acierto"] else "no"
        lines.append(f"| {qid} | {row['pregunta']} | {respuesta} | {row['cita']} | {marca} |")
    lines.extend(
        [
            "",
            f"Aciertos: **{hits}/{len(supported)}** preguntas con soporte cuya respuesta corta contiene la cita. Los aciertos no incluyen las preguntas sin soporte.",
            "",
            "Las preguntas sin soporte no están en el curso. Lo que el modelo escribió no se toma como contenido del material.",
            "",
            "## Pasajes leídos",
            "",
        ]
    )
    for row in questions:
        pages = ", ".join(f"p.{corpus[pid]['page']}" for pid in cinco[row["id"]])
        lines.append(f"- {row['id']}: {pages}")
    lines.append("")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"informe {hits}/{len(supported)} -> {OUT}")


if __name__ == "__main__":
    main()
