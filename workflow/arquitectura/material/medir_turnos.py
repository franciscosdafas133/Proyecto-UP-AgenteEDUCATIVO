#!/usr/bin/env python3
"""E10 y E12 · N2: turnos cortos contra el modelo real, por fluir().

    python medir_turnos.py --veces 5

E10: una respuesta correcta con tildes omitidas («ultimo capitulo») se señala en todas las corridas;
     la misma respuesta bien escrita no recibe ninguna nota.
E12: «gracias», «hola, ¿cómo estás?» y «muchas gracias, me sirvió» no reciben «No tengo soporte».
Guarda extraido/eval/turnos-e10-e12.json.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import responder_pluma as rp

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "extraido" / "eval" / "turnos-e10-e12.json"
RETO = (
    "¡Vamos con un reto de nivel 3! El verbo «entretener» se conjuga como «tener». "
    "Completa en pretérito indefinido: «Nosotros nos … toda la tarde con el … capítulo». ¿Cómo queda la oración?"
)
CON_FALTA = "Nosotros nos entretuvimos toda la tarde con el ultimo capitulo"
SIN_FALTA = "Nosotros nos entretuvimos toda la tarde con el último capítulo"


def responder(mensajes: list[dict]) -> tuple[dict, str]:
    vistos = []
    original = rp.preparar

    def espiar(*a, **k):
        prep = original(*a, **k)
        vistos.append((prep["contenidos"][-1]["parts"][0]["text"] if prep["contenidos"] else "")
                      + "\n\n" + (prep.get("instrucciones_turno") or ""))
        return prep

    rp.preparar = espiar
    try:
        fin = [e for e in rp.fluir({"messages": mensajes, "prueba": None}) if e.get("tipo") == "fin"][0]
    finally:
        rp.preparar = original
    return fin, vistos[-1] if vistos else ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--veces", type=int, default=5)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    os.environ.setdefault("PLUMA_REINTENTOS", "3")
    filas = []
    hilo = [{"role": "user", "content": "quiero practicar normativa"}, {"role": "assistant", "content": RETO}]
    for vez in range(args.veces):
        fin, pedido = responder(hilo + [{"role": "user", "content": CON_FALTA}])
        nota = "Nota ortográfica verificada" in pedido
        senala = bool(re.search(r"último|capítulo", fin["texto"])) and "tilde" in fin["texto"].casefold()
        filas.append({"caso": "E10 con falta", "vez": vez + 1, "nota": nota, "senala": senala, "ok": nota and senala, "texto": fin["texto"]})
        fin, pedido = responder(hilo + [{"role": "user", "content": SIN_FALTA}])
        nota = "Nota ortográfica verificada" in pedido
        filas.append({"caso": "E10 sin falta", "vez": vez + 1, "nota": nota, "ok": not nota, "texto": fin["texto"]})
        for saludo in ("gracias", "hola, ¿cómo estás?"):
            fin, _ = responder([{"role": "user", "content": saludo}])
            ok = fin.get("politica") == "social" and "no tengo soporte" not in fin["texto"].casefold()
            filas.append({"caso": f"E12 {saludo}", "vez": vez + 1, "politica": fin.get("politica"), "ok": ok, "texto": fin["texto"]})
        fin, _ = responder([
            {"role": "user", "content": "¿Qué es un adverbio?"},
            {"role": "assistant", "content": "El adverbio modifica al verbo, al adjetivo o a otro adverbio (p. 37)."},
            {"role": "user", "content": "muchas gracias, me sirvió"},
        ])
        ok = fin.get("politica") == "social" and "no tengo soporte" not in fin["texto"].casefold()
        filas.append({"caso": "E12 gracias tras concepto", "vez": vez + 1, "politica": fin.get("politica"), "ok": ok, "texto": fin["texto"]})
        for f in filas[-5:]:
            print(f"{f['caso']}#{f['vez']}: {'ok' if f['ok'] else 'FALLA'} · {f['texto'][:110]!r}", flush=True)
    pasa = all(f["ok"] for f in filas)
    OUT.write_text(json.dumps({"pasa": pasa, "filas": filas}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("PASA" if pasa else "NO PASA")
    sys.exit(0 if pasa else 1)


if __name__ == "__main__":
    main()
