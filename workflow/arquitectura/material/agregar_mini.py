#!/usr/bin/env python3
"""Agrega las dos pistas socráticas (TASK-61, TASK-67) a los bancos revisados de practicas/.

Una llamada por tema. Cada pista se valida antes de guardarla: no puede traer la idea
ni la frase del material (socratico.filtra) ni la palabra que falta en el hueco. Si un ítem no pasa,
se queda sin «mini» y la práctica usa la pista de siempre. No toca nada más del banco.

Uso: python3 agregar_mini.py [--tema coma] [--seco] [--intentos 3]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import socratico as s

ROOT = Path(__file__).resolve().parent
CARPETA = ROOT / "practicas" / "nivelacion-lenguaje"
MAX_MINI = 320

SISTEMA = """Escribes pistas para una práctica guiada por el método socrático, en un curso universitario de lenguaje. No le hablas al estudiante todavía: devuelves datos.
Para cada ítem escribe "mini": dos pistas, cada una una pregunta (o dos preguntas cortas), tuteando al estudiante. Como Sócrates: no explicas, preguntas para que el estudiante descubra solo lo que no cuadra.
- La primera es indirecta: usa un ejemplo cotidiano, distinto del ejercicio, donde se vea la misma regla, y pregúntale qué pasa en ese ejemplo. Ej.: «Si digo "compré una casa y un auto nuevo", ¿qué es nuevo: solo el auto o las dos cosas? ¿Cómo lo dirías para que hable de las dos?».
- La segunda es más directa: pregunta por lo que debe mirar en la frase del propio ejercicio, un paso más cerca.
- Ninguna dice la respuesta del ejercicio, la forma correcta, el nombre técnico de la regla ni la palabra que falta en el hueco. No copies la idea.
- La pregunta no trae su propia respuesta: no digas cuál es la forma correcta en el ejemplo ni qué género, número o categoría gana; eso lo tiene que decir el estudiante. No ofrezcas dos formas para elegir.
- El ejemplo cotidiano tiene que ser correcto y natural en español.
Responde solo JSON: {"items":[{"id":"...","mini":["...","..."]}]}"""


def items(banco: dict):
    for i, caso in enumerate(banco["casos"]):
        for fase in ("principal", "comprobacion"):
            yield f"c{i}-{fase}", caso[fase]


GENERICAS = s.CLAVES_GENERICAS


def claves_que_delatan(item: dict) -> set[str]:
    """Raíces de la respuesta (claves de sus partes) que el alumno no ve en la pregunta, el hueco ni la pista:
    «vocativ», «concesi». Si una pista las trae, da la respuesta."""
    visibles = s.fichas(" ".join(str(item.get(k) or "") for k in ("pregunta", "reformulacion", "hueco", "pista")))
    claves = {c for parte in item.get("partes") or [] for c in parte.get("claves") or []}
    return {c for c in claves if c not in GENERICAS and not _contiene(visibles, c)}


def _contiene(palabras: list[str], raiz: str) -> bool:
    """Las claves son raíces («vocativ»); las palabras, enteras («vocativo»)."""
    return any(p.startswith(raiz) for p in palabras)


def valida(mini, item: dict) -> list[str] | None:
    if not isinstance(mini, list) or len(mini) != 2:
        return None
    limpias = [str(m).strip() for m in mini]
    delatan = claves_que_delatan(item)
    for m in limpias:
        if not m or len(m) > MAX_MINI or s.filtra(m, item) or any(_contiene(s.fichas(m), c) for c in delatan):
            return None
    return limpias


def pedido(banco: dict) -> str:
    lista = [{"id": clave, "pregunta": it["pregunta"], "idea": it["idea"], "hueco": it.get("hueco"),
              "pista": it.get("pista"), "errores": [e["texto"] for e in it["errores"]]}
             for clave, it in items(banco)]
    return f"Tema: {banco['tema']['nombre']}\n\n" + json.dumps({"items": lista}, ensure_ascii=False, indent=1)


def agregar(ruta: Path, generar_json, seco: bool, intentos: int = 1) -> tuple[int, int]:
    """Cada intento pide de nuevo y solo llena los ítems que todavía no tienen una pista válida."""
    banco = json.loads(ruta.read_text(encoding="utf-8"))
    validas: dict[str, list[str]] = {}
    for _ in range(max(1, intentos)):
        respuesta = s._json(generar_json(SISTEMA, pedido(banco)))
        por_id = {str(x.get("id")): x.get("mini") for x in respuesta.get("items") or [] if isinstance(x, dict)}
        for clave, item in items(banco):
            if clave not in validas and (mini := valida(por_id.get(clave), item)):
                validas[clave] = mini
        if len(validas) == sum(1 for _ in items(banco)):
            break
    total = 0
    for clave, item in items(banco):
        total += 1
        if clave in validas:
            item["mini"] = validas[clave]
        else:
            item.pop("mini", None)
    banco["mini"] = {"fecha": date.today().isoformat(), "revisadas": False, "con_mini": len(validas), "items": total}
    if not seco:
        ruta.write_text(json.dumps(banco, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(validas), total


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--tema")
    args.add_argument("--seco", action="store_true", help="no escribe los archivos")
    args.add_argument("--intentos", type=int, default=3, help="pedidos por tema para llenar los ítems que fallan")
    opciones = args.parse_args()
    from responder_pluma import generar

    def generar_json(sistema: str, usuario: str) -> str:
        return generar("", sistema, usuario, json_mode=True, max_tokens=8192, pensamiento="low")

    rutas = sorted(CARPETA.glob(f"{opciones.tema or '*'}.json"))
    suma = [0, 0]
    for ruta in rutas:
        try:
            buenas, total = agregar(ruta, generar_json, opciones.seco, opciones.intentos)
        except Exception as exc:  # noqa: BLE001 — un tema caído no frena los demás
            print(f"{ruta.stem}: falló ({type(exc).__name__})", file=sys.stderr)
            continue
        suma[0] += buenas
        suma[1] += total
        print(f"{ruta.stem}: {buenas}/{total} ítems con mini explicaciones")
    print(f"TOTAL: {suma[0]}/{suma[1]}")


if __name__ == "__main__":
    main()
