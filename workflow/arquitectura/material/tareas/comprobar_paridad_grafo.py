#!/usr/bin/env python3
"""Paridad de rankings del modo grafo (ING-05): el servicio con PLUMA_CAMINO=grafo ordena igual que la evaluación.

El chat usa DPR (D1) y este modo es experimental. La evaluación (evaluar.py → motor_busqueda.py) y el
servicio (responder_pluma.recuperar) ordenan el grafo con implementaciones separadas. Aquí, sin red, se
dan a ambos los mismos vectores de pregunta (caché de la evaluación) y los mismos hechos filtrados
(caché del filtro «actual»), sobre el mismo grafo del servicio (grafo-umbral-095.json), y se exige el
mismo top 10 y los mismos cinco pasajes tras quitar páginas repetidas.
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
import motor_busqueda as mb
import responder_pluma as rp
from evaluar import CACHE_FIL, CACHE_VEC, PREGUNTAS, filtrar, leer_json, texto_embed
from metricas_eval import recortar_paginas
from vectores_pregunta import HECHO, PASAJE

ROOT = Path(__file__).resolve().parent.parent
GRAFO = ROOT / "extraido" / "grafo-umbral-095.json"
CASOS_GRAFO = 12  # preguntas en las que el filtro deja hechos y entra el PageRank
CASOS_DPR = 3  # preguntas en las que el filtro no deja hechos y el modo grafo cae a DPR


def clave(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def main() -> None:
    cache_vec = leer_json(CACHE_VEC)
    cache_fil = leer_json(CACHE_FIL)
    evaluacion = mb.aplicar_grafo(mb.cargar(), GRAFO)
    paginas = {pid: int(evaluacion["corpus"][pid]["page"]) for pid in evaluacion["passage_ids"]}

    # El servicio, en modo grafo, con la red sustituida por las cachés de la evaluación.
    capturado = {}
    cupo_original = rp.cupo

    def cupo(corpus, ids, scores=None, k=5):
        capturado["ids"] = list(ids)
        return cupo_original(corpus, ids, scores, k)

    camino, indice_previo = config.CAMINO, rp._indice
    reemplazos = {"cupo": cupo, "token": lambda: "", "embed_query": None, "generar": None}
    previos = {nombre: getattr(rp, nombre) for nombre in reemplazos}
    config.CAMINO, rp._indice = "grafo", None
    rp.cupo, rp.token = cupo, reemplazos["token"]
    rp.embed_query = lambda acceso, textos, *a, **k: (acceso, [cache_vec[clave(t)] for t in textos])
    elegidos = {"fact": []}
    rp.generar = lambda *a, **k: json.dumps(elegidos, ensure_ascii=False)

    grafo = dpr = 0
    try:
        for ln in PREGUNTAS.read_text(encoding="utf-8").splitlines():
            if not ln.strip() or (grafo >= CASOS_GRAFO and dpr >= CASOS_DPR):
                continue
            consulta = json.loads(ln)["consulta"]
            t_hecho, t_pasaje = texto_embed(consulta, HECHO, True), texto_embed(consulta, PASAJE, True)
            if clave(t_hecho) not in cache_vec or clave(t_pasaje) not in cache_vec:
                continue
            v_hecho = np.asarray(cache_vec[clave(t_hecho)], dtype=np.float32)
            v_pasaje = np.asarray(cache_vec[clave(t_pasaje)], dtype=np.float32)
            candidatos = mb.candidatos_hechos(evaluacion, v_hecho)
            try:
                kept = filtrar("actual", consulta, candidatos, cache_fil, [""], True)
            except SystemExit:
                continue  # sin filtro en caché para este grafo: no es un caso comparable sin red
            if kept and grafo >= CASOS_GRAFO or not kept and dpr >= CASOS_DPR:
                continue
            if kept:
                esperado = mb.ranking_grafo(evaluacion, v_pasaje, kept, motor="propio")
                grafo += 1
            else:
                esperado = mb.ranking_dpr(evaluacion, v_pasaje)
                dpr += 1
            elegidos["fact"] = [row["triple"] for row in kept]
            servicio = rp.recuperar(consulta)
            top_eval = [row["passage_id"] for row in esperado[:10]]
            assert capturado["ids"][:10] == top_eval, (
                f"«{consulta[:50]}»: el top 10 del servicio no es el de la evaluación\n"
                f"  servicio   {capturado['ids'][:10]}\n  evaluación {top_eval}")
            recorte = [row["passage_id"] for row in recortar_paginas(esperado, paginas, k=5, llenar=True)]
            assert [p["passage_id"] for p in servicio] == recorte, f"«{consulta[:50]}»: los cinco pasajes difieren"
    finally:
        config.CAMINO, rp._indice = camino, indice_previo
        for nombre, valor in previos.items():
            setattr(rp, nombre, valor)
    assert grafo >= 5, f"solo {grafo} casos con PageRank: faltan vectores o filtros en caché"
    print(f"paridad grafo: {grafo} casos con PageRank y {dpr} sin hechos; mismo top 10 y mismo recorte")


if __name__ == "__main__":
    import indice_actual
    indice_actual.saltar_sin_grafo("comprobar_paridad_grafo")
    main()
