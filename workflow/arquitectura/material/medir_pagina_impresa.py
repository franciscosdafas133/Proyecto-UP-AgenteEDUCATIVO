#!/usr/bin/env python3
"""Qué número de página lee el alumno cuando nombra una, con el modelo real y la función de la web.

    python medir_pagina_impresa.py --simulado     # sin red: comprueba el recorrido
    python medir_pagina_impresa.py                # modelo real, en paralelo (cerca de un minuto)

Cada guion va por responder_pluma.fluir con el flujo «agente», como la app. Marca la respuesta si, ya convertida, no
nombra la página que el alumno pidió o nombra una que delata un error (casi siempre la pedida ± 4). La marca es un aviso:
esa página también puede ser una cita legítima, por eso imprime todo. Necesita chat-ia/node_modules. Sale con 1 si hay alguna.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if "--simulado" in sys.argv:
    os.environ["PLUMA_SIN_RED"] = "1"

import config
import medir_flujo
import pagina_impresa
import responder_pluma as rp
from medir_razonar import correr

ROOT = Path(__file__).resolve().parent
CHAT = ROOT.parents[2] / "chat-ia"
WEB = """
const { paginasImpresasEnTexto } = await require("jiti").createJiti(process.cwd() + "/").import("./lib/pagina-impresa.ts");
const textos = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(textos.map((t) => paginasImpresasEnTexto(t))));
"""

# nombre: (mensajes, páginas impresas que debe nombrar la última respuesta, páginas que delatan un error)
GUIONES = {
    "página": (["¿Qué dice la página 11?"], {11}, {7, 15}),
    "pag pegado": (["no entiendo la pag11"], {11}, {7, 15}),
    "hoja del libro": (["explícame la hoja 10 del libro"], {10}, {6, 14}),
    "p. con pregunta": (["En la p. 3, ¿qué partes tiene el párrafo?"], {3}, set()),
    "ejercicios": (["¿Qué hay en la página 12?"], {12}, {8, 16}),
    "dos páginas": (["¿De qué tratan las páginas 10 y 11?"], {10, 11}, {6, 7, 14, 15}),
    "no existe": (["¿Qué dice la página 153?"], set(), {149, 148, 152, 153, 157}),
    "no existe, lejos": (["explícame la pág. 200 del manual"], set(), {196, 148, 152, 200, 204}),
    "mi ensayo": (["En la página 20 de mi ensayo puse un título. ¿Qué es un párrafo analizante?"], set(), {16, 20, 24}),
    "seguimiento": (["¿Qué dice la página 11?", "¿y me das otro ejemplo de eso?"], set(), {7, 15}),
}


def a_la_web(textos: list[str]) -> list[str]:
    """Los textos como los lee el alumno: pasan por paginasImpresasEnTexto (chat-ia/lib/pagina-impresa.ts)."""
    salida = subprocess.run(["node", "-e", f"(async () => {{{WEB}}})()"], cwd=CHAT, input=json.dumps(textos),
                            capture_output=True, text=True, encoding="utf-8", check=True, timeout=60)
    return json.loads(salida.stdout)


def equivocadas(convertida: str, espera: set[int], delatan: set[int]) -> list[str]:
    dichas = set(pagina_impresa.paginas_en_texto(convertida))
    return [f"falta la {n}" for n in sorted(espera - dichas)] + [f"dice la {n}" for n in sorted(delatan & dichas)]


def modelo_simulado(body: dict):
    """Cita la última página que le llegó, o repite lo que pide la nota."""
    nota = "".join(p.get("text") or "" for p in body["contents"][-1]["parts"])
    marcas = [n for n in range(1, 13) if f"[P{n}] página" in nota]
    pedidas = nota.partition("Páginas que el alumno pidió")[2]
    if "no existe en el manual" in nota:
        yield {"text": f"Esa página no está en el manual, que tiene {pagina_impresa.MAX_IMPRESA} páginas."}
    elif marcas:
        yield {"text": "Esa página lo explica " + "".join(f"[P{n}]" for n in marcas if not pedidas or f"[P{n}]" in pedidas) + "."}
    else:
        yield {"text": "Eso lo vemos con el manual."}
    yield {"fin": "STOP", "uso": {}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--simulado", action="store_true", help="sin red y sin modelo")
    ap.add_argument("--paralelo", type=int, default=len(GUIONES))
    args = ap.parse_args()
    config.FLUJO = "agente"
    if args.simulado:
        rp.pedir_flujo = modelo_simulado
        filas = [json.loads(ln) for ln in (ROOT / "extraido" / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        rp.indice = lambda: {"corpus": {f["id"]: f for f in filas}, "version_indice": "simulado"}
    rp.indice()      # se carga una vez, antes de los hilos
    with ThreadPoolExecutor(max_workers=args.paralelo) as pool:
        crudas = [pasos[-1]["pluma"] for pasos in pool.map(correr, [guion for guion, _, _ in GUIONES.values()])]
    malos = 0
    for (nombre, (guion, espera, delatan)), cruda, convertida in zip(GUIONES.items(), crudas, a_la_web(crudas)):
        mal = equivocadas(convertida, espera, delatan)
        malos += bool(mal)
        print(f"\n## {nombre}: {'NÚMERO EQUIVOCADO (' + ', '.join(mal) + ')' if mal else 'bien'}\n"
              f"Pregunta: {' / '.join(guion)}\nCruda: {cruda}\nConvertida: {convertida}")
    print(f"\n{len(GUIONES) - malos} de {len(GUIONES)} bien · gasto {medir_flujo.gasto():.4f} USD")
    sys.exit(1 if malos else 0)


if __name__ == "__main__":
    main()
