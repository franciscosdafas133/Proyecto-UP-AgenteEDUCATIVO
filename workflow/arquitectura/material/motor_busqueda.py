"""Ranking DPR y PageRank. La variante `actual` queda congelada: es la línea base."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from correr_ppr import pagerank, unit
from triples_candidatos import norm

ROOT = Path(__file__).resolve().parent
DAMPING = 0.5
PESO_PASAJE = 0.05
TOP_HECHOS = 5
TOP_FRASES = 5


def min_max(valores: np.ndarray) -> np.ndarray:
    lo = float(np.min(valores))
    hi = float(np.max(valores))
    if hi == lo:
        return np.ones_like(valores, dtype=np.float64)
    return (valores - lo) / (hi - lo)


def _agregar_aristas(names: list[str], edges: list[dict]) -> tuple[np.ndarray, list[tuple[int, int, float]]]:
    index = {name: i for i, name in enumerate(names)}
    size = len(names)
    weights = np.zeros((size, size), dtype=np.float64)
    acc: dict[tuple[int, int], float] = {}
    for edge in edges:
        a = index.get(edge["source"])
        b = index.get(edge["target"])
        if a is None or b is None or a == b:
            continue
        peso = float(edge.get("weight") or edge.get("score") or 1.0)
        weights[a, b] += peso
        weights[b, a] += peso
        clave = (a, b) if a < b else (b, a)
        acc[clave] = acc.get(clave, 0.0) + peso
    triples = [(a, b, peso) for (a, b), peso in acc.items()]
    return weights, triples


def conteo_pasajes(items: list[dict]) -> dict[str, int]:
    cuentas: dict[str, int] = {}
    for item in items:
        if not item.get("ok"):
            continue
        frases = set()
        for tri in item.get("triples") or []:
            if isinstance(tri, list) and len(tri) >= 3:
                frases.add(tri[0])
                frases.add(tri[2])
        for frase in frases:
            cuentas[frase] = cuentas.get(frase, 0) + 1
    return cuentas


def aplicar_grafo(indice: dict, ruta: Path) -> dict:
    """Sustituye pesos y alias por los de un grafo guardado. Los pasajes no cambian."""

    grafo = json.loads(ruta.read_text(encoding="utf-8"))
    nombres = [nodo["id"] for nodo in grafo["nodes"]]
    pesos, aristas = _agregar_aristas(nombres, grafo["edges"])
    nuevo = dict(indice)
    nuevo["names"] = nombres
    nuevo["index"] = {nombre: i for i, nombre in enumerate(nombres)}
    nuevo["weights"] = pesos.astype(np.float32)
    nuevo["aristas"] = aristas
    nuevo["alias"] = grafo.get("alias") or {}
    return nuevo


def cargar(root: Path | None = None) -> dict:
    base = root or ROOT
    extra = base / "extraido"
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in (extra / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    emb = json.loads((extra / "embeddings.json").read_text(encoding="utf-8"))
    openie = json.loads((extra / "openie-corpus.json").read_text(encoding="utf-8"))["items"]
    graph = json.loads((extra / "grafo-completo.json").read_text(encoding="utf-8"))
    triples: dict[str, list] = {}
    for item in openie:
        if not item.get("ok"):
            continue
        for i, tri in enumerate(item["triples"]):
            triples[f"{item['id']}#{i}"] = tri
    fact_ids = [fid for fid in emb["fact"] if fid in triples]
    passage_ids = [node["id"] for node in graph["nodes"] if node["kind"] == "passage"]
    names = [node["id"] for node in graph["nodes"]]
    fact_matrix = norm(np.asarray([emb["fact"][fid] for fid in fact_ids], dtype=np.float32))
    pmatrix = np.asarray([emb["passage"][pid] for pid in passage_ids], dtype=np.float32)
    pmatrix = pmatrix / np.maximum(np.linalg.norm(pmatrix, axis=1, keepdims=True), 1e-8)
    weights, aristas = _agregar_aristas(names, graph["edges"])
    return {
        "corpus": corpus,
        "triples": triples,
        "fact_ids": fact_ids,
        "fact_matrix": fact_matrix,
        "passage_ids": passage_ids,
        "names": names,
        "index": {name: i for i, name in enumerate(names)},
        "weights": weights.astype(np.float32),
        "aristas": aristas,
        "pmatrix": pmatrix,
        "conteos": conteo_pasajes(openie),
        "paginas": {pid: int(corpus[pid]["page"]) for pid in passage_ids if pid in corpus},
    }


def candidatos_hechos(indice: dict, vector_hecho: np.ndarray, k: int = TOP_HECHOS, normalizar: bool = False) -> list[dict]:
    puntajes = indice["fact_matrix"] @ unit(np.asarray(vector_hecho, dtype=np.float32))
    puntajes = np.asarray(puntajes, dtype=np.float64)
    if normalizar:
        puntajes = min_max(puntajes)
    orden = np.argsort(-puntajes)[:k]
    filas = []
    for j in orden:
        fid = indice["fact_ids"][int(j)]
        filas.append(
            {
                "fact_id": fid,
                "triple": indice["triples"][fid],
                "score": float(puntajes[int(j)]),
            }
        )
    return filas


def ranking_dpr(indice: dict, vector_pasaje: np.ndarray) -> list[dict]:
    densos = indice["pmatrix"] @ unit(np.asarray(vector_pasaje, dtype=np.float32))
    densos = np.asarray(densos, dtype=np.float64)
    orden = sorted(
        range(len(indice["passage_ids"])),
        key=lambda i: (-float(densos[i]), indice["passage_ids"][i]),
    )
    return [
        {"passage_id": indice["passage_ids"][i], "score": float(densos[i])}
        for i in orden
    ]


def _nodo(indice: dict, frase: str) -> int | None:
    nodo = indice["index"].get(frase)
    if nodo is not None:
        return nodo
    alias = indice.get("alias") or {}
    canonico = alias.get(frase)
    if canonico is None:
        from entidades import clave

        canonico = alias.get(clave(frase))
    if canonico is not None:
        return indice["index"].get(canonico)
    return indice["index"].get(str(frase).casefold())


def _semillas_frases(
    indice: dict,
    hechos: list[dict],
    dividir_pasajes: bool,
) -> tuple[np.ndarray, np.ndarray]:
    size = len(indice["names"])
    pesos = np.zeros(size, dtype=np.float64)
    ocurre = np.zeros(size, dtype=np.float64)
    for hecho in hechos:
        puntaje = float(hecho["score"])
        for frase in (hecho["triple"][0], hecho["triple"][2]):
            nodo = _nodo(indice, str(frase))
            if nodo is None:
                continue
            peso = puntaje
            if dividir_pasajes:
                n = int(indice["conteos"].get(frase, 0))
                if n > 0:
                    peso = puntaje / n
            pesos[nodo] += peso
            ocurre[nodo] += 1
    with np.errstate(divide="ignore", invalid="ignore"):
        promedio = np.divide(pesos, ocurre, out=np.zeros_like(pesos), where=ocurre != 0)
    return promedio, ocurre


def _reset_pasajes(indice: dict, densos: np.ndarray, peso_pasaje: float) -> np.ndarray:
    lo, hi = float(densos.min()), float(densos.max())
    span = hi - lo if hi > lo else 1.0
    escalados = (densos - lo) / span * peso_pasaje
    reset = np.zeros(len(indice["names"]), dtype=np.float64)
    for pid, puntaje in zip(indice["passage_ids"], escalados):
        nodo = indice["index"].get(pid)
        if nodo is not None:
            reset[nodo] = float(puntaje)
    return reset


def pagerank_igraph(n: int, aristas: list[tuple[int, int, float]], reset: np.ndarray) -> np.ndarray:
    import igraph as ig

    grafo = ig.Graph(n=n, edges=[(a, b) for a, b, _ in aristas], directed=False)
    if aristas:
        grafo.es["weight"] = [peso for _, _, peso in aristas]
    prob = np.where(np.isnan(reset) | (reset < 0), 0, reset).astype(np.float64)
    if float(prob.sum()) <= 0:
        prob = np.ones(n, dtype=np.float64)
    puntajes = grafo.personalized_pagerank(
        vertices=range(n),
        damping=DAMPING,
        directed=False,
        weights="weight" if aristas else None,
        reset=prob.tolist(),
        implementation="prpack",
    )
    return np.asarray(puntajes, dtype=np.float64)


def ranking_grafo(
    indice: dict,
    vector_pasaje: np.ndarray,
    hechos: list[dict],
    motor: str = "propio",
    dividir_pasajes: bool = False,
) -> list[dict]:
    """`motor` es `propio` (40 iteraciones) o `igraph` (personalized_pagerank)."""

    densos = indice["pmatrix"] @ unit(np.asarray(vector_pasaje, dtype=np.float32))
    densos = np.asarray(densos, dtype=np.float64)
    if not hechos:
        return ranking_dpr(indice, vector_pasaje)
    frases, _ = _semillas_frases(indice, hechos, dividir_pasajes)
    orden_frases = sorted(
        (i for i in range(len(frases)) if frases[i] > 0),
        key=lambda i: (-float(frases[i]), indice["names"][i]),
    )[:TOP_FRASES]
    reset = _reset_pasajes(indice, densos, PESO_PASAJE)
    for i in orden_frases:
        reset[i] = float(frases[i])
    if motor == "igraph":
        rango = pagerank_igraph(len(indice["names"]), indice["aristas"], reset)
    elif motor == "propio":
        rango = np.asarray(pagerank(indice["weights"], reset.astype(np.float32)), dtype=np.float64)
    else:
        raise ValueError(motor)
    orden = sorted(
        range(len(indice["passage_ids"])),
        key=lambda i: (
            -float(rango[indice["index"][indice["passage_ids"][i]]]),
            indice["passage_ids"][i],
        ),
    )
    return [
        {
            "passage_id": indice["passage_ids"][i],
            "score": float(rango[indice["index"][indice["passage_ids"][i]]]),
        }
        for i in orden
    ]
