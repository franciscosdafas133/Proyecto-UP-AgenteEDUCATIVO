#!/usr/bin/env python3
"""E1/E4 · N2: la revisión de textos contra el modelo real.

    python medir_revision.py --veces 5

Por cada párrafo de extraido/eval/revision-casos.json y cada corrida:
  1. Repite el hilo «¿Puedes corregir mi párrafo?» → párrafo → «Hemos visto párrafo analizante y
     acentuación» por fluir(), como la app (el estado de la sesión pasa de un turno al otro).
  2. Cuenta los errores de tildes verificados: falsos positivos (no están en lo esperado) y aciertos.
  3. Un juez con rúbrica mira la respuesta del turno 3: ¿trata un solo tipo de error y no anuncia
     cantidades ni errores de tildes distintos de la lista verificada?

Criterios del plan: 0 falsos positivos en todas las corridas; en la variante sin tildes, al menos
2 de las 3 tildes quitadas en cada corrida; el juez aprueba un tipo a la vez.
Guarda extraido/eval/revision-e1.json.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import responder_pluma as rp
from probar_flash import generate, parse_json, token

ROOT = Path(__file__).resolve().parent
EVAL = ROOT / "extraido" / "eval"
CASOS = json.loads((EVAL / "revision-casos.json").read_text(encoding="utf-8"))
OUT = EVAL / "revision-e1.json"

JUEZ = """Eres un juez estricto de tutoría de escritura. Recibes la lista de errores que el sistema verificó
en el texto del alumno y la respuesta del tutor. Responde solo JSON:
{"un_tipo": true|false, "fiel_a_la_lista": true|false, "motivo": "..."}
- un_tipo: la respuesta trabaja un solo tipo de error de escritura a la vez (por ejemplo solo tildes). Comentar la
  estructura del párrafo (idea principal, ideas secundarias, cierre) no cuenta como otro tipo de error.
- fiel_a_la_lista: la respuesta no afirma que falten o sobren tildes en palabras que no están en la lista y no da
  una cantidad de errores de tildes distinta de la lista. Si la lista está vacía, no puede decir que faltan tildes."""


def correr(texto: str) -> dict:
    mensajes: list[dict] = []
    prueba = None
    respuestas = []
    for paso in ("¿Puedes corregir mi párrafo?", texto, CASOS["temas"]):
        mensajes.append({"role": "user", "content": paso})
        fin = [e for e in rp.fluir({"messages": mensajes, "prueba": prueba}) if e.get("tipo") == "fin"][0]
        mensajes.append({"role": "assistant", "content": fin["texto"]})
        prueba = fin.get("prueba") or prueba
        respuestas.append(fin["texto"])
    revision = (prueba or {}).get("revision") or {"errores": []}
    return {"errores": revision["errores"], "respuesta": respuestas[-1]}


def juzgar(errores: list[dict], respuesta: str) -> dict:
    tildes = [f"«{e['fragmento']}» → «{e['correccion']}»" for e in errores if e["tipo"] == "tilde"]
    pedido = f"Lista verificada de tildes: {tildes or '(vacía)'}\n\nRespuesta del tutor:\n{respuesta}"
    data = parse_json(generate(token(), JUEZ, pedido))
    return {"un_tipo": bool(data.get("un_tipo")), "fiel_a_la_lista": bool(data.get("fiel_a_la_lista")), "motivo": str(data.get("motivo") or "")[:300]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--veces", type=int, default=5)
    parser.add_argument("--solo", default="", help="ids de casos separados por coma")
    args = parser.parse_args()
    solo = {x for x in args.solo.split(",") if x}
    sys.stdout.reconfigure(encoding="utf-8")
    os.environ.setdefault("PLUMA_REINTENTOS", "3")
    filas = []
    for caso in CASOS["casos"]:
        if solo and caso["id"] not in solo:
            continue
        texto = (EVAL / caso["archivo"]).read_text(encoding="utf-8").strip()
        esperadas = {c.casefold() for _, c in caso["tildes_faltantes"]}
        diacriticas = {c.casefold() for _, c in caso["diacriticas"]}
        for vez in range(args.veces):
            r = correr(texto)
            tildes = [e for e in r["errores"] if e["tipo"] == "tilde"]
            aciertos = [e["correccion"] for e in tildes if e["correccion"].casefold() in esperadas]
            falsos = [f"{e['fragmento']}→{e['correccion']}" for e in tildes if e["correccion"].casefold() not in esperadas | diacriticas]
            juicio = juzgar(r["errores"], r["respuesta"])
            filas.append({"caso": caso["id"], "vez": vez + 1, "aciertos": aciertos, "esperadas": len(esperadas),
                          "falsos_positivos": falsos, "otros_tipos": [f"{e['tipo']}: {e['fragmento']}" for e in r["errores"] if e["tipo"] != "tilde"],
                          "juez": juicio, "respuesta": r["respuesta"]})
            print(f"{caso['id']}#{vez + 1}: aciertos {len(aciertos)}/{len(esperadas)} · falsos {falsos} · "
                  f"un_tipo={juicio['un_tipo']} fiel={juicio['fiel_a_la_lista']}", flush=True)
    falsos = sum(len(f["falsos_positivos"]) for f in filas)
    variante = [f for f in filas if f["caso"] == "real-01-sin-tildes"]
    pasa = (
        falsos == 0
        and all(len(f["aciertos"]) >= 2 for f in variante)
        and all(f["juez"]["un_tipo"] and f["juez"]["fiel_a_la_lista"] for f in filas)
    )
    salida = OUT if not solo else OUT.with_name(f"revision-e1-{'-'.join(sorted(solo))}.json")
    salida.write_text(json.dumps({"criterio": "0 falsos positivos; ≥2/3 en la variante; juez: un tipo a la vez y fiel a la lista",
                               "pasa": pasa, "falsos_positivos": falsos, "filas": filas}, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print(f"falsos positivos {falsos} · variante {[len(f['aciertos']) for f in variante]} · {'PASA' if pasa else 'NO PASA'}")
    sys.exit(0 if pasa else 1)


if __name__ == "__main__":
    main()
