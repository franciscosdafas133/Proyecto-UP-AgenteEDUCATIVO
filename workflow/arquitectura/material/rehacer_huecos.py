#!/usr/bin/env python3
"""TASK-67: rehace la pista 3 («Completa la frase») de los ítems donde la frase trae la respuesta.

El ___ tiene que ir donde está la respuesta («viej___»), no en la justificación. Cada frase nueva se
valida con socratico.hueco_delata y debe tener ___. Los ítems que ya están bien no se tocan.

Uso: python3 rehacer_huecos.py [--tema adjetivo] [--seco] [--intentos 3]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import socratico as s
from agregar_mini import CARPETA, items

MAX_HUECO = 260

SISTEMA = """Escribes la pista «Completa la frase» de una práctica guiada de un curso universitario de lenguaje. No le hablas al estudiante todavía: devuelves datos.
Para cada ítem escribe "hueco": una sola frase para completar que lleve a la respuesta, tuteando o en impersonal.
- El espacio ___ va justo en lo que responde la pregunta: la forma correcta, el sí o el no, la categoría o el signo. Puedes dejar la primera letra o sílaba: «viej___», «duodéc___».
- El resto de la frase puede decir la regla, pero nunca la respuesta: no escribas la forma correcta ni la palabra que va en el espacio.
- Si la respuesta es un sí o un no, el espacio va en el sí o el no.
- Si se pregunta por una tilde o una letra, el espacio tapa justo esa sílaba o letra: «car___ter», «re___ne», «qui___o». Una palabra de tres letras o menos va entera en el espacio: «___».
- "no_escribas": palabras (o raíces, con …) que no pueden aparecer en la frase; justo esas van en el espacio.
Ejemplos:
- Respuesta «Debe escribirse «viejos» porque concuerda con los dos sustantivos.» → «Si el adjetivo va después de los dos sustantivos, concuerda con ambos; por eso se escribe «viej___».»
- Respuesta «No es un adjetivo: es un sintagma preposicional.» → ««De metal» ___ es un adjetivo, porque se une al sustantivo con una preposición.»
Responde solo JSON: {"items":[{"id":"...","hueco":"..."}]}"""


def valido(hueco, item: dict) -> str | None:
    if not isinstance(hueco, str):
        return None
    hueco = " ".join(hueco.split())
    if "___" not in hueco or len(hueco) > MAX_HUECO:
        return None
    if s.hueco_delata({**item, "hueco": hueco}) or s.filtra(hueco, item):
        return None
    return hueco


def prohibidas(item: dict) -> list[str]:
    """Lo que delata la respuesta: formas citadas y claves de la primera parte que la pregunta no muestra."""
    vistas = s._visibles(item).casefold()
    visibles = s.fichas(s._visibles(item))
    primera = item["partes"][0]
    formas = [f.strip("«»\"“”'") for f in s.FORMA_CITADA.findall(primera["texto"]) if f.strip("«»\"“”'").casefold() not in vistas]
    claves = [c for c in primera.get("claves") or []
              if c not in s.CLAVES_GENERICAS and not any(v.startswith(c) for v in visibles)]
    return formas + [f"{c}…" for c in claves]


def pedido(tema: str, pendientes: list[tuple[str, dict]]) -> str:
    lista = [{"id": clave, "pregunta": it["pregunta"], "respuesta": it["idea"],
              "lo_que_responde": it["partes"][0]["texto"], "no_escribas": prohibidas(it)} for clave, it in pendientes]
    return f"Tema: {tema}\n\n" + json.dumps({"items": lista}, ensure_ascii=False, indent=1)


def rehacer(ruta: Path, generar_json, seco: bool, intentos: int) -> tuple[int, int]:
    banco = json.loads(ruta.read_text(encoding="utf-8"))
    pendientes = [(clave, it) for clave, it in items(banco) if not it.get("hueco") or s.hueco_delata(it)]
    total = len(pendientes)
    for _ in range(max(1, intentos)):
        if not pendientes:
            break
        respuesta = s._json(generar_json(SISTEMA, pedido(banco["tema"]["nombre"], pendientes)))
        por_id = {str(x.get("id")): x.get("hueco") for x in respuesta.get("items") or [] if isinstance(x, dict)}
        quedan = []
        for clave, item in pendientes:
            nuevo = valido(por_id.get(clave), item)
            if nuevo:
                item["hueco"] = nuevo
            else:
                quedan.append((clave, item))
        pendientes = quedan
    if not seco and total:
        ruta.write_text(json.dumps(banco, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return total - len(pendientes), total


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--tema")
    args.add_argument("--seco", action="store_true", help="no escribe los archivos")
    args.add_argument("--intentos", type=int, default=3)
    opciones = args.parse_args()
    from responder_pluma import generar

    def generar_json(sistema: str, usuario: str) -> str:
        return generar("", sistema, usuario, json_mode=True, max_tokens=8192, pensamiento="low")

    suma = [0, 0]
    for ruta in sorted(CARPETA.glob(f"{opciones.tema or '*'}.json")):
        try:
            buenas, total = rehacer(ruta, generar_json, opciones.seco, opciones.intentos)
        except Exception as exc:  # noqa: BLE001 — un tema caído no frena los demás
            print(f"{ruta.stem}: falló ({type(exc).__name__})", file=sys.stderr)
            continue
        suma[0] += buenas
        suma[1] += total
        print(f"{ruta.stem}: {buenas}/{total} frases rehechas")
    print(f"TOTAL: {suma[0]}/{suma[1]}")


if __name__ == "__main__":
    main()
