#!/usr/bin/env python3
"""Reconstruye el índice. Por defecto solo rearma el grafo con el umbral de config.

`python run_indexacion.py --desde-cero` escribe un manifiesto con los hashes de
entrada (páginas, corpus, OpenIE, embeddings) y rearma el grafo 0,95. No llama a
la red: la segmentación, el OpenIE y los embeddings se reusan si ya están en
`extraido/`. Regenerarlos exige Vertex y se documenta en el manifiesto.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

import config
from entidades import clave, conservar

ROOT = Path(__file__).resolve().parent
EXTRA = ROOT / "extraido"


def _unit(matrix: np.ndarray) -> np.ndarray:
    normas = np.linalg.norm(matrix, axis=1, keepdims=True)
    normas[normas == 0] = 1.0
    return matrix / normas


def sha_de(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def reconstruir(destino: Path, umbral: float | None = None, vectores_entidad: dict | None = None) -> str:
    if umbral is None:
        umbral = config.UMBRAL_SINONIMIA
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
        "llm_model": config.MODELO_LLM_INDICE,
        "embedding_model": emb.get("model") or config.MODELO_EMBED_INDICE,
        "alias": {key: alias[key] for key in sorted(alias)},
        "nodes": [nodos[key] for key in sorted(nodos)],
        "edges": aristas,
    }
    crudo = json.dumps(grafo, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(crudo)
    return hashlib.sha256(crudo).hexdigest()


def desfase_titulos() -> dict:
    """Compara los títulos del corpus versionado con los que produciría segmentar hoy."""

    from segmentar_pasajes import MIN_WORDS, chunks_of, clean, is_toc, title_of, words

    paginas = [
        json.loads(ln)
        for ln in (EXTRA / "paginas.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    esperados = []
    for row in paginas:
        text = clean(row["text"])
        if is_toc(text) or len(words(text)) < 40:
            continue
        for chunk in chunks_of(text):
            if len(words(chunk)) < MIN_WORDS:
                continue
            esperados.append(title_of(chunk, row["page"]))
    actuales = [
        json.loads(ln)["title"]
        for ln in (EXTRA / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    distintos = sum(1 for a, b in zip(actuales, esperados) if a != b) + abs(len(actuales) - len(esperados))
    return {"pasajes_corpus": len(actuales), "pasajes_segmentar": len(esperados), "titulos_distintos": distintos}


def manifiesto_desde_cero(destino: Path, digest: str, umbral: float, desfase: dict) -> dict:
    entradas = {
        "paginas": sha_de(EXTRA / "paginas.jsonl"),
        "corpus": sha_de(EXTRA / "corpus-grafo.jsonl"),
        "openie": sha_de(EXTRA / "openie-corpus.json"),
        "embeddings": sha_de(EXTRA / "embeddings.json"),
    }
    pasos = ["verificar_titulos_vs_segmentar", "grafo"]
    return {
        "umbral": umbral,
        "proyecto": config.PROYECTO,
        "modelo_embed": config.MODELO_EMBED_INDICE,
        "dimensiones": config.DIMENSIONES_INDICE,
        "modelo_llm": config.MODELO_LLM_INDICE,
        "indice_version": config.INDICE_VERSION,
        "entradas": entradas,
        "grafo": digest,
        "grafo_archivo": destino.name,
        "red": "no se llamó",
        "pasos": pasos,
        "desfase_corpus": desfase,
        "nota": (
            "No se regeneró el corpus ni los embeddings: el desfase de títulos queda "
            "registrado. grafo-completo.json es histórico de la línea base; el "
            "experimento 0,95 es grafo-umbral-095.json."
        ),
    }


def main() -> None:
    umbral = config.UMBRAL_SINONIMIA
    args = [a for a in sys.argv[1:] if a]
    if args and not args[0].startswith("--"):
        umbral = float(args[0])
    destino = EXTRA / "grafo-umbral-095.json"
    if "--desde-cero" in args:
        desfase = desfase_titulos()
        if desfase["titulos_distintos"]:
            print(
                f"aviso: corpus desfasado titulos_distintos={desfase['titulos_distintos']} "
                f"(corpus={desfase['pasajes_corpus']} segmentar={desfase['pasajes_segmentar']})",
                flush=True,
            )
        digest = reconstruir(destino, umbral)
        manifiesto = manifiesto_desde_cero(destino, digest, umbral, desfase)
        (EXTRA / "eval" / "manifiesto-indice.json").write_text(
            json.dumps(manifiesto, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"hash {digest} umbral {umbral}")
        return
    digest = reconstruir(destino, umbral)
    print(f"hash {digest} umbral {umbral}")


if __name__ == "__main__":
    main()
