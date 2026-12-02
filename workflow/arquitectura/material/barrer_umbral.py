#!/usr/bin/env python3
"""Barrer de umbral de sinonimia con los vectores y el filtro ya cacheados."""

import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np

from evaluar import CACHE_FIL, CACHE_VEC, texto_embed
from metricas_eval import cobertura_todos, ids_de, resumir
from motor_busqueda import _agregar_aristas, candidatos_hechos, cargar, ranking_dpr, ranking_grafo
from run_indexacion import reconstruir
from vectores_pregunta import HECHO, PASAJE

ROOT = Path(__file__).resolve().parent
UMBRALES = (0.80, 0.85, 0.90, 0.95)


def vector(cache: dict, texto: str) -> list[float]:
    clave = hashlib.sha256(texto.encode("utf-8")).hexdigest()
    if clave not in cache:
        raise SystemExit(f"falta vector {clave[:12]}")
    return cache[clave]


def hechos_de(cache: dict, variante: str, pregunta: str, candidatos: list[dict]) -> list[dict]:
    firma = {"variante": variante, "pregunta": pregunta, "ids": [row["fact_id"] for row in candidatos]}
    clave = hashlib.sha256(json.dumps(firma, ensure_ascii=False).encode("utf-8")).hexdigest()
    if clave not in cache:
        return []
    ids = set(cache[clave])
    return [row for row in candidatos if row["fact_id"] in ids]


def main() -> None:
    indice = cargar(ROOT)
    cache_vec = json.loads(CACHE_VEC.read_text(encoding="utf-8"))
    cache_fil = json.loads(CACHE_FIL.read_text(encoding="utf-8"))
    preguntas = [
        json.loads(ln)
        for ln in (ROOT / "extraido" / "eval" / "preguntas-v1.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    preparados = []
    for fila in preguntas:
        vec_p = np.asarray(vector(cache_vec, texto_embed(fila["consulta"], PASAJE, True)), dtype=np.float32)
        vec_h = np.asarray(vector(cache_vec, texto_embed(fila["consulta"], HECHO, True)), dtype=np.float32)
        candidatos = candidatos_hechos(indice, vec_h, normalizar=False)
        preparados.append((fila, vec_p, hechos_de(cache_fil, "actual", fila["consulta"], candidatos)))
    informe = []
    for umbral in UMBRALES:
        ruta = Path(tempfile.mkdtemp()) / "grafo.json"
        reconstruir(ruta, umbral)
        grafo = json.loads(ruta.read_text(encoding="utf-8"))
        pesos, aristas = _agregar_aristas([nodo["id"] for nodo in grafo["nodes"]], grafo["edges"])
        nombres = [nodo["id"] for nodo in grafo["nodes"]]
        local = dict(indice)
        local["names"] = nombres
        local["index"] = {nombre: i for i, nombre in enumerate(nombres)}
        local["weights"] = pesos.astype(np.float32)
        local["aristas"] = aristas
        local["alias"] = grafo.get("alias") or {}
        filas = []
        for fila, vec_p, hechos in preparados:
            if hechos:
                ranking = ranking_grafo(local, vec_p, hechos, motor="propio", dividir_pasajes=False)
                usa = True
            else:
                ranking = ranking_dpr(indice, vec_p)
                usa = False
            ids = ids_de(ranking)
            soporte = fila["soporte"]
            filas.append(
                {
                    "conjunto": fila["conjunto"],
                    "soporte": soporte,
                    "cobertura_top5": cobertura_todos(ids, soporte, 5),
                    "usa_grafo": usa,
                    "hit1": bool(ids) and bool(soporte) and ids[0] in set(soporte),
                    "recall_5": None if not soporte else len(set(ids[:5]) & set(soporte)) / len(soporte),
                    "latencia_ms": 0,
                }
            )
        informe.append(
            {
                "umbral": umbral,
                "aristas": len(grafo["edges"]),
                "dificil": resumir(filas, "dificil"),
                "directa": resumir(filas, "directa"),
            }
        )
        print(json.dumps(informe[-1], ensure_ascii=False), flush=True)
    salida = ROOT / "extraido" / "eval" / "umbral-sinonimia.json"
    salida.write_text(json.dumps({"variantes": informe}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
