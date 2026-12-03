#!/usr/bin/env python3
"""Evalúa una variante de recuperación sobre extraido/eval/preguntas-v1.jsonl.

`python evaluar.py --variante actual` repite la línea base si existe la caché.
El juez de respuestas no entra en esta comparación.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np

from filtro_variantes import prompt_de, quedarse_con
from metricas_eval import cobertura_todos, hit_primero, ids_de, recall_en, recortar_paginas, resumir
from motor_busqueda import candidatos_hechos, ranking_dpr, ranking_grafo
from probar_flash import generate, parse_json, token
from vectores_pregunta import HECHO, PASAJE, embed_query

ROOT = Path(__file__).resolve().parent
EVAL = ROOT / "extraido" / "eval"
PREGUNTAS = EVAL / "preguntas-v1.jsonl"
LINEA = EVAL / "linea-base.json"
CACHE_VEC = EVAL / "cache-vectores.json"
CACHE_FIL = EVAL / "cache-filtro.json"

VARIANTES = {
    "dpr": {"filtro": None, "motor": None, "normalizar": False, "dividir": False, "prefijo": True, "llenar": False},
    "actual": {"filtro": "actual", "motor": "propio", "normalizar": False, "dividir": False, "prefijo": True, "llenar": False},
    "filtro_ejemplos": {"filtro": "ejemplos", "motor": "propio", "normalizar": False, "dividir": False, "prefijo": True, "llenar": False},
    "filtro_ids": {"filtro": "ids", "motor": "propio", "normalizar": False, "dividir": False, "prefijo": True, "llenar": False},
    "ppr_paper": {"filtro": "ejemplos", "motor": "igraph", "normalizar": True, "dividir": True, "prefijo": True, "llenar": False},
    "sin_prefijo": {"filtro": "actual", "motor": "propio", "normalizar": False, "dividir": False, "prefijo": False, "llenar": False},
    "recorte": {"filtro": "actual", "motor": "propio", "normalizar": False, "dividir": False, "prefijo": True, "llenar": True},
}


def sha_archivo(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for bloque in iter(lambda: fh.read(1 << 20), b""):
            digest.update(bloque)
    return digest.hexdigest()


def leer_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def guardar_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def preguntas() -> list[dict]:
    return [json.loads(ln) for ln in PREGUNTAS.read_text(encoding="utf-8").splitlines() if ln.strip()]


def texto_embed(pregunta: str, instruccion: str, prefijo: bool) -> str:
    if prefijo:
        return f"Instruct: {instruccion}\nQuery: {pregunta}"
    return pregunta


def vector(texto: str, cache: dict, acceso: list[str], sin_red: bool) -> list[float]:
    clave = hashlib.sha256(texto.encode("utf-8")).hexdigest()
    if clave in cache:
        return cache[clave]
    if sin_red:
        raise SystemExit(f"falta el vector en caché y --sin-red está activo: {clave[:12]}")
    acceso[0], vectores = embed_query(acceso[0], [texto])
    cache[clave] = vectores[0]
    guardar_json(CACHE_VEC, cache)
    return vectores[0]


def filtrar(variante: str, pregunta: str, candidatos: list[dict], cache: dict, acceso: list[str], sin_red: bool) -> list[dict]:
    firma = {
        "variante": variante,
        "pregunta": pregunta,
        "ids": [row["fact_id"] for row in candidatos],
    }
    clave = hashlib.sha256(json.dumps(firma, ensure_ascii=False).encode("utf-8")).hexdigest()
    if clave in cache:
        ids = set(cache[clave])
        return [row for row in candidatos if row["fact_id"] in ids]
    if sin_red:
        raise SystemExit(f"falta el filtro en caché y --sin-red está activo: {clave[:12]}")
    sistema, usuario = prompt_de(variante, pregunta, candidatos)
    crudo = {}
    try:
        crudo = parse_json(generate(acceso[0], sistema, usuario))
    except (json.JSONDecodeError, SystemExit, KeyError, IndexError):
        crudo = {}
    kept = quedarse_con(variante, crudo, candidatos)
    cache[clave] = [row["fact_id"] for row in kept]
    guardar_json(CACHE_FIL, cache)
    time.sleep(0.2)
    return kept


def metricas_de(fila: dict, ranking: list[dict], recorte: list[dict], usa_grafo: bool, latencia_ms: float) -> dict:
    ids = ids_de(ranking)
    soporte = fila.get("soporte") or []
    return {
        "id": fila["id"],
        "conjunto": fila["conjunto"],
        "tipo": fila["tipo"],
        "soporte": soporte,
        "hit1": hit_primero(ids, soporte),
        "recall_2": recall_en(ids, soporte, 2),
        "recall_5": recall_en(ids, soporte, 5),
        "recall_10": recall_en(ids, soporte, 10),
        "cobertura_top5": cobertura_todos(ids, soporte, 5),
        "cobertura_recorte": cobertura_todos(ids_de(recorte), soporte, len(recorte) or 5),
        "usa_grafo": usa_grafo,
        "latencia_ms": latencia_ms,
        "ranking_10": ids[:10],
        "tras_recorte": [item["passage_id"] for item in recorte],
    }


def unir_hilo(anclados: list[dict], extra: list[dict], mismo: bool) -> list[dict]:
    """Igual que pasajes_del_hilo: tres del ancla y completa hasta cinco."""

    if mismo:
        return anclados[:5]
    salida = list(anclados[:3])
    paginas = {item["page"] for item in salida}
    for grupo in (extra, anclados[3:]):
        for pasaje in grupo:
            if len(salida) >= 5:
                return salida
            if pasaje["page"] in paginas:
                continue
            salida.append(pasaje)
            paginas.add(pasaje["page"])
    return salida


def evaluar_variante(nombre: str, indice: dict, sin_red: bool, ruta_preguntas: Path = PREGUNTAS) -> dict:
    cfg = VARIANTES[nombre]
    cache_vec = leer_json(CACHE_VEC)
    cache_fil = leer_json(CACHE_FIL)
    acceso = ["" if sin_red else token()]
    banco = [json.loads(ln) for ln in ruta_preguntas.read_text(encoding="utf-8").splitlines() if ln.strip()]

    def rankear(texto: str) -> tuple[list[dict], list[dict], bool]:
        vec_pasaje = vector(texto_embed(texto, PASAJE, cfg["prefijo"]), cache_vec, acceso, sin_red)
        if cfg["filtro"] is None:
            ranking = ranking_dpr(indice, np.asarray(vec_pasaje, dtype=np.float32))
            return ranking, recortar_paginas(ranking, indice["paginas"], k=5, llenar=True), False
        vec_hecho = vector(texto_embed(texto, HECHO, cfg["prefijo"]), cache_vec, acceso, sin_red)
        candidatos = candidatos_hechos(
            indice,
            np.asarray(vec_hecho, dtype=np.float32),
            normalizar=cfg["normalizar"],
        )
        kept = filtrar(cfg["filtro"], texto, candidatos, cache_fil, acceso, sin_red)
        if kept:
            ranking = ranking_grafo(
                indice,
                np.asarray(vec_pasaje, dtype=np.float32),
                kept,
                motor=cfg["motor"],
                dividir_pasajes=cfg["dividir"],
            )
        else:
            ranking = ranking_dpr(indice, np.asarray(vec_pasaje, dtype=np.float32))
        recorte = recortar_paginas(ranking, indice["paginas"], k=5, llenar=cfg["llenar"])
        return ranking, recorte, bool(kept)

    filas = []
    for fila in banco:
        inicio = time.perf_counter()
        ranking, recorte, usa_grafo = rankear(fila["consulta"])
        usuarios = [m.get("content", "") for m in fila.get("mensajes") or [] if m.get("role") == "user"]
        if fila.get("tipo") == "varios_turnos" and len(usuarios) >= 2:
            from responder_pluma import ancla_del_hilo

            ancla = ancla_del_hilo(usuarios)
            _, anclados, _ = rankear(ancla)
            if usuarios[-1] == ancla:
                recorte = anclados
            else:
                _, extra, _ = rankear(usuarios[-1])
                recorte = unir_hilo(anclados, extra, False)
        filas.append(metricas_de(fila, ranking, recorte, usa_grafo, (time.perf_counter() - inicio) * 1000))
        print(f"{nombre} {fila['id']} grafo={filas[-1]['usa_grafo']} recorte={len(filas[-1]['tras_recorte'])}", flush=True)
    return {
        "variante": nombre,
        "config": {k: v for k, v in cfg.items()},
        "resumen": {
            "todo": resumir(filas),
            "directa": resumir(filas, "directa"),
            "dificil": resumir(filas, "dificil"),
            "fuera": resumir(filas, "fuera"),
        },
        "filas": filas,
    }


def congelar(nombre: str, resultado: dict, grafo: Path) -> None:
    base = leer_json(LINEA)
    base.pop("indice", None)
    base.setdefault("variantes", {})
    base["fecha"] = "2026-12-02"
    base["variantes"][nombre] = {
        "indice": {
            "embeddings": sha_archivo(ROOT / "extraido" / "embeddings.json"),
            "grafo": sha_archivo(grafo),
            "grafo_archivo": grafo.name,
        },
        "resumen": resultado["resumen"],
        "ranking_10": {fila["id"]: fila["ranking_10"] for fila in resultado["filas"]},
        "tras_recorte": {fila["id"]: fila["tras_recorte"] for fila in resultado["filas"]},
        "usa_grafo": {fila["id"]: fila["usa_grafo"] for fila in resultado["filas"]},
    }
    guardar_json(LINEA, base)


def comprobar(nombre: str, resultado: dict, grafo: Path) -> None:
    base = leer_json(LINEA)
    guardado = base.get("variantes", {}).get(nombre)
    if not guardado:
        raise SystemExit(f"no hay línea base para {nombre}")
    declarado = guardado.get("indice", {}).get("grafo")
    if declarado and declarado != sha_archivo(grafo):
        raise SystemExit(f"{nombre}: el grafo {grafo.name} no es el de la línea base")
    for fila in resultado["filas"]:
        if fila["ranking_10"] != guardado["ranking_10"][fila["id"]]:
            raise SystemExit(f"{nombre} {fila['id']}: el top 10 no coincide con la línea base")
        if fila["tras_recorte"] != guardado["tras_recorte"][fila["id"]]:
            raise SystemExit(f"{nombre} {fila['id']}: el recorte no coincide con la línea base")
    print(f"linea base {nombre} reproducida")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variante", required=True, choices=sorted(VARIANTES))
    parser.add_argument("--congelar", action="store_true")
    parser.add_argument("--comprobar", action="store_true")
    parser.add_argument("--sin-red", action="store_true")
    parser.add_argument("--grafo", default="")
    parser.add_argument("--preguntas", default="")
    args = parser.parse_args()
    from motor_busqueda import aplicar_grafo, cargar

    def resolver(pedido: str, defecto: Path) -> Path:
        if not pedido:
            return defecto
        camino = Path(pedido)
        if camino.is_file():
            return camino.resolve()
        junto = ROOT / pedido
        if junto.is_file():
            return junto.resolve()
        raise SystemExit(f"no está {pedido}")

    grafo = resolver(args.grafo, ROOT / "extraido" / "grafo-completo.json")
    ruta = resolver(args.preguntas, PREGUNTAS)
    indice = aplicar_grafo(cargar(ROOT), grafo)
    resultado = evaluar_variante(args.variante, indice, args.sin_red, ruta)
    if not args.comprobar:
        salida = EVAL / "corridas" / f"{args.variante}.json"
        guardar_json(salida, resultado)
    resumen = resultado["resumen"]
    print(json.dumps({"variante": args.variante, "directa": resumen["directa"], "dificil": resumen["dificil"]}, ensure_ascii=False))
    if args.congelar:
        congelar(args.variante, resultado, grafo)
        print(f"congelada {LINEA}")
    if args.comprobar:
        comprobar(args.variante, resultado, grafo)


if __name__ == "__main__":
    main()
