#!/usr/bin/env python3
"""Acierto por F1 normalizado. El juez LLM es opcional y no entra en la línea base."""

import json
import os
from pathlib import Path

from metricas_eval import acierto_respuesta, contiene_cita, f1_normalizado

ROOT = Path(__file__).resolve().parent
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
RESP = ROOT / "extraido" / "lectura" / "respuestas.json"
OUT = ROOT / "extraido" / "lectura" / "aciertos.json"
UMBRAL = 0.5
RUBRICA = (
    "Califica si la respuesta dice lo mismo que la cita del material. "
    "Una paráfrasis correcta cuenta. Una palabra suelta o una contradicción no. "
    'Responde solo JSON {"acierto": true, "fidelidad": 0} con fidelidad 0, 1 o 2.'
)


def juzgar(cita: str, respuesta: str) -> dict | None:
    if os.environ.get("PLUMA_JUEZ") != "1":
        return None
    from probar_flash import generate, parse_json, token

    usuario = "Cita:\n" + cita + "\n\nRespuesta:\n" + respuesta
    try:
        data = parse_json(generate(token(), RUBRICA, usuario))
    except (json.JSONDecodeError, SystemExit, KeyError, IndexError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("acierto"), bool):
        return None
    return data


def main() -> None:
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    answers = json.loads(RESP.read_text(encoding="utf-8"))["items"]
    items = {}
    for row in questions:
        if row["sin_soporte"]:
            items[row["id"]] = {"sin_soporte": True, "acierto": False, "f1": 0.0, "juez": None}
            continue
        respuesta = answers[row["id"]]["respuesta"]
        puntaje = f1_normalizado(row["cita"], respuesta)
        contencion = contiene_cita(row["cita"], respuesta)
        det = acierto_respuesta(row["cita"], respuesta)
        juez = juzgar(row["cita"], respuesta)
        acierto = det or bool(juez and juez.get("acierto"))
        items[row["id"]] = {
            "sin_soporte": False,
            "acierto": acierto,
            "acierto_determinista": det,
            "contencion": contencion,
            "f1": round(puntaje, 4),
            "juez": juez,
        }
    con_juez = [row for row in items.values() if row.get("juez") is not None]
    acuerdo = sum(
        1 for row in con_juez if bool(row["acierto_determinista"]) == bool(row["juez"].get("acierto"))
    )
    OUT.write_text(
        json.dumps(
            {
                "umbral_f1": UMBRAL,
                "juez_activo": os.environ.get("PLUMA_JUEZ") == "1",
                "acuerdo_f1_juez": {"n": len(con_juez), "iguales": acuerdo},
                "items": items,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    hits = sum(1 for row in items.values() if row["acierto"])
    supported = sum(1 for row in items.values() if not row["sin_soporte"])
    print(f"aciertos {hits}/{supported} juez {len(con_juez)} acuerdo {acuerdo}/{len(con_juez)}")


if __name__ == "__main__":
    main()
