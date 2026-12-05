#!/usr/bin/env python3
"""Repite los guiones del chat de la prueba docente (4/12) contra el modelo real, por fluir().

    python repetir_guiones.py G1 --etiqueta base        # un guion
    python repetir_guiones.py G1 G4 H --veces 3         # varios, tres veces

Cada turno pasa por el mismo camino que el servidor: pasajes, política, flujo y cierre.
El estado de la sesión (prueba/revisión) viaja de un turno al siguiente como en la app.
Guarda extraido/eval/guiones/<etiqueta>.json con lo que vio el alumno en cada paso.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import responder_pluma as rp

ROOT = Path(__file__).resolve().parent
EVAL = ROOT / "extraido" / "eval"
PARRAFO = (EVAL / "parrafo-real-01.txt").read_text(encoding="utf-8").strip()

GUIONES = {
    "G1": ["¿Puedes corregir mi párrafo?", PARRAFO, "Hemos visto párrafo analizante y acentuación", "no las veo", "no entiendo"],
    "G4": [
        "quiero practicar normativa",
        "Dame un reto de nivel 3 con el verbo entretener en pretérito indefinido.",
        "Nosotros nos entretuvimos toda la tarde con el ultimo capitulo",
    ],
    "H": ["¿Cuál es el sujeto de «Los niños juegan»?"],
    "S": ["gracias"],
    "S2": ["hola, ¿cómo estás?"],
    "S3": ["¿Qué es un adverbio?", "muchas gracias, me sirvió"],
}


def correr(guion: list[str]) -> list[dict]:
    mensajes: list[dict] = []
    prueba = None
    pasos = []
    for texto in guion:
        mensajes.append({"role": "user", "content": texto})
        inicio = time.perf_counter()
        fin = None
        for evento in rp.fluir({"messages": mensajes, "prueba": prueba}):
            if evento.get("tipo") == "fin":
                fin = evento
        assert fin is not None
        respuesta = fin["texto"]
        mensajes.append({"role": "assistant", "content": respuesta})
        if fin.get("prueba"):
            prueba = fin["prueba"]
        pasos.append(
            {
                "alumno": texto[:120] + ("…" if len(texto) > 120 else ""),
                "politica": fin.get("politica"),
                "fin_modelo": fin.get("fin_modelo"),
                "segundos": round(time.perf_counter() - inicio, 1),
                "revision": (prueba or {}).get("revision") if isinstance(prueba, dict) else None,
                "pluma": respuesta,
            }
        )
    return pasos


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("guiones", nargs="+")
    parser.add_argument("--veces", type=int, default=1)
    parser.add_argument("--etiqueta", default="")
    args = parser.parse_args()
    salida = {"fecha": time.strftime("%Y-%m-%d %H:%M"), "corridas": []}
    for nombre in args.guiones:
        for vez in range(args.veces):
            pasos = correr(GUIONES[nombre])
            salida["corridas"].append({"guion": nombre, "vez": vez + 1, "pasos": pasos})
            for paso in pasos:
                print(f"[{nombre}#{vez + 1}] {paso['politica']} · {paso['fin_modelo']} · {paso['segundos']} s · {paso['alumno'][:50]}")
    destino = EVAL / "guiones" / f"{args.etiqueta or '-'.join(args.guiones)}.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(destino.relative_to(ROOT))


if __name__ == "__main__":
    main()
