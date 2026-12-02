#!/usr/bin/env python3
"""Reconstruye el grafo desde el OpenIE y los embeddings ya guardados.

Dos corridas seguidas dan el mismo sha256. No llama a la red.
El corpus OpenIE actual se extrajo sin el ejemplo few-shot (AD-2).
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from entidades import clave, conservar

ROOT = Path(__file__).resolve().parent
EXTRA = ROOT / "extraido"


def _unit(matrix: np.ndarray) -> np.ndarray:
    normas = np.linalg.norm(matrix, axis=1, keepdims=True)
    normas[normas == 0] = 1.0
    return matrix / normas


def reconstruir(destino: Path, umbral: float = 0.8, vectores_entidad: dict | None = None) -> str:
    openie = json.loads((EXTRA / "openie-corpus.json").read_text(encoding="utf-8"))
    emb = json.loads((EXTRA / "embeddings.json").read_text(encoding="utf-8"))
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in (EXTRA / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    entidades = vectores_entidad if vectores_entidad is not None else emb["entity"]
    grupos: dict[str, list[str]] = defaultdict(list)
    for nombre in entidades:
        grupos[clave(nombre) or clave("vacio")].append(nombre)
    canonico = {}
    alias = {}
    for key, nombres in grupos.items():
        elegido = sorted(nombres, key=lambda nombre: (nombres.count(nombre) * -1, nombre))[0]
        for nombre in nombres:
            canonico[nombre] = elegido
            alias[clave(nombre)] = elegido
    nodos = {}
    for item in openie["items"]:
        pid = item["id"]
        if pid in corpus:
            nodos[pid] = {"id": pid, "kind": "passage", "page": corpus[pid]["page"], "source_id": corpus[pid].get("source_id")}
    relaciones: dict[tuple, dict] = {}
    contextos: set[tuple[str, str]] = set()
    for item in openie["items"]:
        if not item.get("ok"):
            continue
        vistos = set()
        for tri in item.get("triples") or []:
            if not (isinstance(tri, list) and len(tri) >= 3):
                continue
            sub = canonico.get(tri[0], tri[0])
            obj = canonico.get(tri[2], tri[2])
            if sub not in nodos:
                nodos[sub] = {"id": sub, "kind": "entity", "name": sub, "key": clave(sub)}
            if obj not in nodos:
                nodos[obj] = {"id": obj, "kind": "entity", "name": obj, "key": clave(obj)}
            vistos.add(sub)
            vistos.add(obj)
            marca = (sub, obj, str(tri[1]))
            fila = relaciones.setdefault(
                marca,
                {"kind": "relation", "source": sub, "target": obj, "predicate": str(tri[1]), "weight": 0, "passage_ids": []},
            )
            fila["weight"] += 1
            if item["id"] not in fila["passage_ids"]:
                fila["passage_ids"].append(item["id"])
        for nombre in vistos:
            contextos.add((item["id"], nombre))
    for fila in relaciones.values():
        fila["passage_ids"] = sorted(fila["passage_ids"])
    nombres = sorted(nombre for nombre in entidades if conservar(nombre))
    vectores = []
    validos = []
    for nombre in nombres:
        if nombre not in entidades:
            continue
        validos.append(canonico.get(nombre, nombre))
        vectores.append(entidades[nombre])
    sinonimos = []
    if len(validos) > 1:
        matrix = _unit(np.asarray(vectores, dtype=np.float32))
        puntajes = matrix @ matrix.T
        np.fill_diagonal(puntajes, -1.0)
        vistos_par = set()
        k = min(100, len(validos) - 1)
        for i, origen in enumerate(validos):
            orden = np.argpartition(-puntajes[i], kth=k - 1)[:k]
            orden = orden[np.argsort(-puntajes[i, orden])]
            agregados = 0
            for j in orden:
                score = float(puntajes[i, int(j)])
                if score < umbral or agregados >= 100:
                    break
                destino_n = validos[int(j)]
                if destino_n == origen:
                    continue
                par = tuple(sorted((origen, destino_n)))
                if par in vistos_par:
                    continue
                vistos_par.add(par)
                sinonimos.append(
                    {
                        "kind": "synonymy",
                        "source": par[0],
                        "target": par[1],
                        "score": round(score, 6),
                        "weight": round(score, 6),
                    }
                )
                agregados += 1
    aristas = []
    aristas.extend(sorted(relaciones.values(), key=lambda row: (row["source"], row["target"], row["predicate"])))
    aristas.extend(
        {"kind": "context", "source": a, "target": b, "passage_id": a, "weight": 1}
        for a, b in sorted(contextos)
    )
    aristas.extend(sorted(sinonimos, key=lambda row: (row["source"], row["target"])))
    grafo = {
        "directed": False,
        "synonymy_threshold": umbral,
        "llm_model": "gemini-3.5-flash",
        "embedding_model": emb.get("model"),
        "alias": {key: alias[key] for key in sorted(alias)},
        "nodes": [nodos[key] for key in sorted(nodos)],
        "edges": aristas,
    }
    crudo = json.dumps(grafo, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(crudo)
    return hashlib.sha256(crudo).hexdigest()


def main() -> None:
    import sys

    umbral = float(sys.argv[1]) if len(sys.argv) > 1 else 0.8
    destino = EXTRA / "grafo-reconstruido.json"
    digest = reconstruir(destino, umbral)
    print(f"hash {digest} umbral {umbral}")


if __name__ == "__main__":
    main()
