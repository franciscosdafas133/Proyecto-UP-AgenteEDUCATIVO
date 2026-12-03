#!/usr/bin/env python3
"""Reembebe las entidades con SEMANTIC_SIMILARITY y mide la cobertura del conjunto difícil."""

import json
import tempfile
from pathlib import Path

import numpy as np

from barrer_umbral import hechos_de, vector
from calcular_embeddings import token
from evaluar import CACHE_FIL, CACHE_VEC, texto_embed
from metricas_eval import cobertura_todos, ids_de, resumir
from motor_busqueda import _agregar_aristas, candidatos_hechos, cargar, ranking_dpr, ranking_grafo
from run_indexacion import reconstruir
from vectores_pregunta import HECHO, PASAJE, embed_query

ROOT = Path(__file__).resolve().parent
SALIDA = ROOT / "extraido" / "eval" / "embeddings-similitud.json"


def embeber() -> dict:
    if SALIDA.is_file():
        hecho = json.loads(SALIDA.read_text(encoding="utf-8"))
        if hecho.get("completo"):
            return hecho["vectores"]
        vectores = hecho.get("vectores") or {}
    else:
        vectores = {}
    base = json.loads((ROOT / "extraido" / "embeddings.json").read_text(encoding="utf-8"))["entity"]
    pendientes = [nombre for nombre in base if nombre not in vectores]
    acceso = token()
    for i in range(0, len(pendientes), 16):
        grupo = pendientes[i : i + 16]
        acceso, lote = embed_query(acceso, grupo, task_type="SEMANTIC_SIMILARITY")
        for nombre, vec in zip(grupo, lote):
            vectores[nombre] = vec
        SALIDA.write_text(
            json.dumps({"completo": False, "n": len(vectores), "vectores": vectores}, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"similitud {len(vectores)}", flush=True)
    SALIDA.write_text(
        json.dumps({"completo": True, "n": len(vectores), "vectores": vectores}, ensure_ascii=False),
        encoding="utf-8",
    )
    return vectores


def cubrir(vectores: dict, umbral: float) -> dict:
    indice = cargar(ROOT)
    cache_vec = json.loads(CACHE_VEC.read_text(encoding="utf-8"))
    cache_fil = json.loads(CACHE_FIL.read_text(encoding="utf-8"))
    preguntas = [
        json.loads(ln)
        for ln in (ROOT / "extraido" / "eval" / "preguntas-v1.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    ruta = Path(tempfile.mkdtemp()) / "grafo.json"
    reconstruir(ruta, umbral, vectores)
    grafo = json.loads(ruta.read_text(encoding="utf-8"))
    pesos, aristas = _agregar_aristas([nodo["id"] for nodo in grafo["nodes"]], grafo["edges"])
    nombres = [nodo["id"] for nodo in grafo["nodes"]]
    local = dict(indice)
    local.update(
        {
            "names": nombres,
            "index": {nombre: i for i, nombre in enumerate(nombres)},
            "weights": pesos.astype(np.float32),
            "aristas": aristas,
            "alias": grafo.get("alias") or {},
        }
    )
    filas = []
    for fila in preguntas:
        vec_p = np.asarray(vector(cache_vec, texto_embed(fila["consulta"], PASAJE, True)), dtype=np.float32)
        vec_h = np.asarray(vector(cache_vec, texto_embed(fila["consulta"], HECHO, True)), dtype=np.float32)
        candidatos = candidatos_hechos(indice, vec_h, normalizar=False)
        hechos = hechos_de(cache_fil, "actual", fila["consulta"], candidatos)
        if hechos:
            ranking = ranking_grafo(local, vec_p, hechos, motor="propio", dividir_pasajes=False)
        else:
            ranking = ranking_dpr(indice, vec_p)
        ids = ids_de(ranking)
        soporte = fila["soporte"]
        filas.append(
            {
                "conjunto": fila["conjunto"],
                "soporte": soporte,
                "cobertura_top5": cobertura_todos(ids, soporte, 5),
                "hit1": bool(ids) and bool(soporte) and ids[0] in set(soporte),
                "recall_5": None if not soporte else len(set(ids[:5]) & set(soporte)) / len(soporte),
                "latencia_ms": 0,
                "usa_grafo": bool(hechos),
            }
        )
    return {"umbral": umbral, "aristas": len(grafo["edges"]), "dificil": resumir(filas, "dificil"), "directa": resumir(filas, "directa")}


def main() -> None:
    vectores = embeber()
    informe = [cubrir(vectores, umbral) for umbral in (0.80, 0.95)]
    ruta = ROOT / "extraido" / "eval" / "task-type-similitud.json"
    ruta.write_text(json.dumps({"task_type": "SEMANTIC_SIMILARITY", "variantes": informe}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(informe, ensure_ascii=False))


if __name__ == "__main__":
    main()
