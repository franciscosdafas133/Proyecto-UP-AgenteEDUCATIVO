#!/usr/bin/env python3
"""Genera borradores por tema a partir de los bancos guiados y los solucionarios locales."""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import ejercicios as e
import responder_pluma as pluma
import socratico

NUMEROS = {
    tema: [numero] for numero, tema in enumerate(e.TEMAS, 1)
    if tema not in ("letras", "correo", "repaso")
} | {"letras": [19, 20], "correo": [21], "repaso": [23]}


def ejemplos_locales(tema: str, local: Path) -> dict:
    base = socratico.banco_archivo(e.CURSO["id"], tema)
    guiados = []
    if base:
        for caso in base["casos"]:
            guiados.extend({"consigna": i["pregunta"], "respuesta": i["idea"]}
                           for i in (caso["principal"], caso["comprobacion"]))
        guiados.append({"consigna": base["cierre"]["pregunta"], "respuesta": base["cierre"]["idea"]})
    muestra = []
    for numero in NUMEROS[tema]:
        for ruta in sorted((local / "_texto").glob(f"{numero}.*.txt")):
            lineas = ruta.read_text(encoding="utf-8").splitlines()
            consignas = [s.strip() for s in lineas if re.match(r"^(?:[IVX]+[.)]|\d+[.)])\s+\D", s.strip()) and "⟦" not in s]
            claves = [s.strip() for s in lineas if "⟦c" in s or "⟦x" in s or "⟦h" in s]
            muestra.append({"consignas": consignas[:18], "respuestas_marcadas": claves[:14]})
    return {"guiados": guiados, "solucionarios": muestra}


def gemini(sistema: str, pedido: str) -> str:
    return pluma.generar("", sistema, pedido, json_mode=True, max_tokens=8192, pensamiento="minimal")


def comparar_lote(items: list[dict], fuentes: list[dict]) -> list[dict]:
    sistema = (
        "Resuelve cada ejercicio independientemente solo con el manual. "
        "Devuelve JSON {resultados: [{id, soluciones}]} donde soluciones son mapas de id "
        "de campo a respuesta, y para redacción usa {id, respuesta, requisitos, viable} "
        "con una respuesta modelo y los requisitos efectivamente satisfechos.\n" + e.ESQUEMA
    )
    pedido = json.dumps({"ejercicios": [e.publico(i) for i in items], "manual": fuentes}, ensure_ascii=False)
    dato = e.objeto(gemini(sistema, pedido)).get("resultados")
    if not isinstance(dato, list):
        return []
    por_id = {r.get("id"): r for r in dato if isinstance(r, dict) and isinstance(r.get("id"), str)}
    verificados = []
    for item in items:
        res = por_id.get(item["id"], {})
        if item["formato"] == "redaccion":
            valido = res.get("viable") is True and bool(res.get("respuesta")) and bool(res.get("requisitos"))
        else:
            soluciones = res.get("soluciones")
            claras = [b for b in soluciones if isinstance(b, dict)] if isinstance(soluciones, list) else []
            claves = item["soluciones"]
            valido = (bool(claras)
                      and all(any(e.equivalentes(a, b) for b in claras) for a in claves)
                      and all(any(e.equivalentes(a, b) for a in claves) for b in claras))
        if valido:
            verificados.append(item)
    return verificados


def generar(tema: str, local: Path, total: int) -> tuple[str, int]:
    destino = local / "_borrador" / f"{tema}.json"
    rango = e.TEMAS[tema]
    corpus = pluma._corpus_y_pasajes()[0]
    fuentes = socratico.pasajes_tema(corpus, rango["desde"], rango["hasta"])
    ejemplos = ejemplos_locales(tema, local)
    if not ejemplos["guiados"] or not ejemplos["solucionarios"]:
        raise ValueError(f"Faltan ejemplos guiados o solucionario para {tema}")
    banco = json.loads(destino.read_text(encoding="utf-8")) if destino.exists() else {"estado": "borrador", "tema": tema, "ejercicios": []}
    items = {item["id"]: item for item in banco["ejercicios"]}
    for intento in range(8):
        if len(items) >= total:
            break
        formatos = list(e.FORMATOS[tema])
        necesarios = [f for f in formatos if sum(i["formato"] == f for i in items.values()) < 2]
        lote = e.generar_ejercicios(tema, necesarios or formatos, fuentes, gemini,
                                   ejemplos, min(8, total - len(items)),
                                   (f"{i['enunciado']} {i['texto']}" for i in items.values()),
                                   verificar=lambda *_: True)
        candidatos = [i for i in lote if i["id"] not in items]
        for item in comparar_lote(candidatos, fuentes) if candidatos else []:
            items[item["id"]] = item
        banco["ejercicios"] = list(items.values())
        temporal = destino.with_suffix(".tmp")
        temporal.write_text(json.dumps(banco, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporal.replace(destino)
        print(f"{tema}: {len(items)}/{total} (ronda {intento + 1})", flush=True)
    return tema, len(items)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tema", choices=list(e.TEMAS), action="append")
    parser.add_argument("--local", type=Path, default=e.ROOT.parents[2] / "Solucionarios")
    parser.add_argument("--total", type=int, default=15)
    parser.add_argument("--paralelo", type=int, default=3)
    args = parser.parse_args()
    args.local.joinpath("_borrador").mkdir(exist_ok=True)
    pluma._corpus_y_pasajes()
    temas = list(dict.fromkeys(args.tema or e.TEMAS))
    faltantes = []
    with ThreadPoolExecutor(max_workers=args.paralelo) as pool:
        futuros = {pool.submit(generar, tema, args.local, args.total): tema for tema in temas}
        for futuro in as_completed(futuros):
            tema = futuros[futuro]
            try:
                _, cantidad = futuro.result()
            except (Exception, SystemExit) as exc:
                print(f"{tema}: {type(exc).__name__}", file=sys.stderr, flush=True)
                cantidad = 0
            if cantidad < args.total:
                faltantes.append(tema)
    if faltantes:
        print(f"Borradores incompletos: {', '.join(sorted(faltantes))}", file=sys.stderr)
    return bool(faltantes)


if __name__ == "__main__":
    raise SystemExit(main())
