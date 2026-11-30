#!/usr/bin/env python3
"""Compara preguntas leídas del material con los pasajes que devuelve la recuperación.

Las preguntas y las citas las fija este archivo de entrada. El modelo solo recupera.
"""

import json
import sys
import time
import urllib.error
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from correr_ppr import pagerank, unit  # noqa: E402
from probar_flash import generate, parse_json, token  # noqa: E402
from triples_candidatos import norm  # noqa: E402
from vectores_pregunta import embed_query  # noqa: E402

LECTURA = ROOT / "extraido" / "lectura"
PREG = LECTURA / "preguntas.jsonl"
CORPUS = ROOT / "extraido" / "corpus-grafo.jsonl"
EMB = ROOT / "extraido" / "embeddings.json"
OPENIE = ROOT / "extraido" / "openie-corpus.json"
GRAFO = ROOT / "extraido" / "grafo-completo.json"
VEC = LECTURA / "vectores.json"
CAND = LECTURA / "candidatos.json"
FILT = LECTURA / "filtrados.json"
PPR = LECTURA / "ppr.json"
OUT = ROOT / "informe-lectura.md"

HECHO = "Dada una pregunta, recupera hechos en tripletes relevantes que coincidan con esta pregunta."
PASAJE = "Dada una pregunta, recupera documentos relevantes que mejor respondan a la pregunta."
SYSTEM = (
    "Filtra hechos según su relevancia para la pregunta. "
    "Selecciona como máximo 4 hechos de la lista. "
    'Si ninguno sirve, devuelve {"fact": []}. '
    "No inventes hechos. Responde solo JSON {\"fact\": [[sujeto, predicado, objeto], ...]}."
)
K = 5
TOP = 5


def load_questions() -> list[dict]:
    return [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]


def check_citas(rows: list[dict], corpus: dict[str, dict]) -> None:
    for row in rows:
        if row["sin_soporte"]:
            continue
        for pid in row["soporte"]:
            text = corpus[pid]["text"]
            if row["cita"] not in text:
                raise SystemExit(f"{row['id']}: la cita no está en {pid}")


def embed(rows: list[dict]) -> dict:
    if VEC.exists():
        return json.loads(VEC.read_text(encoding="utf-8"))["items"]
    texts = []
    keys = []
    for row in rows:
        texts.append(f"Instruct: {HECHO}\nQuery: {row['pregunta']}")
        keys.append((row["id"], "hecho"))
        texts.append(f"Instruct: {PASAJE}\nQuery: {row['pregunta']}")
        keys.append((row["id"], "pasaje"))
    access = token()
    vectors = []
    for i in range(0, len(texts), 8):
        access, batch = embed_query(access, texts[i : i + 8])
        vectors.extend(batch)
        time.sleep(0.3)
    items = {}
    for (qid, kind), vec in zip(keys, vectors):
        items.setdefault(qid, {})[kind] = vec
    VEC.write_text(json.dumps({"model": "gemini-embedding-001", "items": items}, ensure_ascii=False), encoding="utf-8")
    return items


def candidates(vectors: dict) -> dict:
    if CAND.exists():
        return json.loads(CAND.read_text(encoding="utf-8"))["items"]
    facts = json.loads(EMB.read_text(encoding="utf-8"))["fact"]
    triples = {}
    for item in json.loads(OPENIE.read_text(encoding="utf-8"))["items"]:
        if not item["ok"]:
            continue
        for i, tri in enumerate(item["triples"]):
            triples[f"{item['id']}#{i}"] = tri
    ids = [fid for fid in facts if fid in triples]
    matrix = norm(np.asarray([facts[fid] for fid in ids], dtype=np.float32))
    items = {}
    for qid, vecs in vectors.items():
        query = norm(np.asarray([vecs["hecho"]], dtype=np.float32))[0]
        scores = matrix @ query
        order = np.argsort(-scores)[:K]
        items[qid] = {
            "triples": [
                {"fact_id": ids[int(j)], "triple": triples[ids[int(j)]], "score": round(float(scores[int(j)]), 6)}
                for j in order
            ]
        }
    CAND.write_text(json.dumps({"linking_top_k": K, "items": items}, ensure_ascii=False), encoding="utf-8")
    return items


def filter_facts(rows: list[dict], cand: dict) -> dict:
    if FILT.exists():
        return json.loads(FILT.read_text(encoding="utf-8"))["items"]
    access = token()
    items = {}
    for row in rows:
        qid = row["id"]
        triples = [item["triple"] for item in cand[qid]["triples"]]
        by_key = {
            json.dumps([x.casefold().strip() for x in tri], ensure_ascii=False): item["fact_id"]
            for item, tri in zip(cand[qid]["triples"], triples)
        }
        user = "Pregunta:\n" + row["pregunta"] + "\n\nCandidatos:\n" + json.dumps({"fact": triples}, ensure_ascii=False)
        chosen = []
        for attempt in range(4):
            try:
                raw = generate(access, SYSTEM, user)
                chosen = parse_json(raw).get("fact") or []
                break
            except (json.JSONDecodeError, TimeoutError, urllib.error.URLError, OSError):
                time.sleep(4 * (attempt + 1))
                access = token()
            except SystemExit as exc:
                if "429" not in str(exc) and "503" not in str(exc):
                    chosen = []
                    break
                time.sleep(8 * (attempt + 1))
                access = token()
        kept = []
        for tri in chosen:
            if not (isinstance(tri, list) and len(tri) == 3):
                continue
            key = json.dumps([str(x).casefold().strip() for x in tri], ensure_ascii=False)
            fact_id = by_key.get(key)
            if fact_id and fact_id not in kept:
                kept.append(fact_id)
            if len(kept) == 4:
                break
        items[qid] = {"fact_ids": kept}
        print(f"filtro {qid} {len(kept)}", flush=True)
        time.sleep(0.4)
    FILT.write_text(json.dumps({"max_facts": 4, "model": "gemini-3.5-flash", "items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
    return items


def rank(rows: list[dict], vectors: dict, cand: dict, filtered: dict) -> dict:
    if PPR.exists():
        return json.loads(PPR.read_text(encoding="utf-8"))["items"]
    passages = json.loads(EMB.read_text(encoding="utf-8"))["passage"]
    graph = json.loads(GRAFO.read_text(encoding="utf-8"))
    passage_ids = [node["id"] for node in graph["nodes"] if node["kind"] == "passage"]
    names = [node["id"] for node in graph["nodes"]]
    index = {name: i for i, name in enumerate(names)}
    size = len(names)
    weights = np.zeros((size, size), dtype=np.float32)
    for edge in graph["edges"]:
        a = index.get(edge["source"])
        b = index.get(edge["target"])
        if a is None or b is None or a == b:
            continue
        weight = float(edge.get("score") or 1.0)
        weights[a, b] += weight
        weights[b, a] += weight
    matrix = np.asarray([passages[pid] for pid in passage_ids], dtype=np.float32)
    matrix = matrix / np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-8)
    items = {}
    for row in rows:
        qid = row["id"]
        chosen = set(filtered[qid]["fact_ids"])
        scores = {}
        counts = {}
        for item in cand[qid]["triples"]:
            if item["fact_id"] not in chosen:
                continue
            for phrase in (item["triple"][0], item["triple"][2]):
                scores[phrase] = scores.get(phrase, 0.0) + item["score"]
                counts[phrase] = counts.get(phrase, 0) + 1
        phrases = sorted(
            ({"frase": phrase, "score": scores[phrase] / counts[phrase]} for phrase in scores),
            key=lambda item: item["score"],
            reverse=True,
        )[:5]
        camino = "ppr" if chosen else "solo_pasajes"
        query = unit(np.asarray(vectors[qid]["pasaje"], dtype=np.float32))
        dense = matrix @ query
        order = np.argsort(-dense)
        if camino == "solo_pasajes":
            ranking = [{"passage_id": passage_ids[int(j)], "score": round(float(dense[int(j)]), 6)} for j in order[:200]]
        else:
            reset = np.zeros(size, dtype=np.float32)
            for phrase in phrases:
                node = index.get(phrase["frase"])
                if node is not None:
                    reset[node] = phrase["score"]
            lo, hi = float(dense.min()), float(dense.max())
            span = hi - lo if hi > lo else 1.0
            scaled = (dense - lo) / span * 0.05
            for pid, score in zip(passage_ids, scaled):
                reset[index[pid]] = float(score)
            ranked = pagerank(weights, reset)
            passage_rank = sorted(((pid, float(ranked[index[pid]])) for pid in passage_ids), key=lambda item: item[1], reverse=True)
            ranking = [{"passage_id": pid, "score": round(score, 6)} for pid, score in passage_rank[:200]]
        items[qid] = {"camino": camino, "ranking": ranking}
        print(f"ppr {qid} {camino} {ranking[0]['passage_id']}", flush=True)
    PPR.write_text(json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8")
    return items


def write_report(rows: list[dict], corpus: dict[str, dict], ranked: dict) -> None:
    hits = 0
    supported = 0
    lines = [
        "# Lectura contra recuperación",
        "",
        "Las preguntas y las respuestas las leí del PDF. El modelo no las redactó. La comparación mira si el pasaje donde está la cita aparece entre los 5 que devuelve la recuperación.",
        "",
        "| Id | Tema | Pregunta | Respuesta leída | Página esperada | Páginas devueltas | Lugar | Acierto |",
        "|---|---|---|---|---|---|---|---|",
    ]
    details = ["", "## Detalle", ""]
    for row in rows:
        top = ranked[row["id"]]["ranking"][:TOP]
        pages = []
        for item in top:
            src = corpus[item["passage_id"]]
            pages.append(f"p.{src['page']}")
        if row["sin_soporte"]:
            lugar = "sin soporte"
            acierto = "sin soporte"
            esperada = "—"
        else:
            supported += 1
            gold = row["soporte"]
            found = next((i + 1 for i, item in enumerate(top) if item["passage_id"] in gold), None)
            if found:
                hits += 1
                lugar = str(found)
                acierto = "sí"
            else:
                lugar = "fuera"
                acierto = "no"
            esperada = ", ".join(f"p.{corpus[pid]['page']}" for pid in gold)
        pregunta = row["pregunta"].replace("|", "/")
        respuesta = row["respuesta"].replace("|", "/")
        lines.append(
            f"| {row['id']} | {row['tema']} | {pregunta} | {respuesta} | {esperada} | {', '.join(pages)} | {lugar} | {acierto} |"
        )
        details.append(f"### {row['id']} {row['pregunta']}")
        details.append("")
        details.append(respuesta)
        details.append("")
        details.append(f"Camino: {ranked[row['id']]['camino']}.")
        for n, item in enumerate(top, start=1):
            src = corpus[item["passage_id"]]
            marca = ""
            if item["passage_id"] in row["soporte"]:
                marca = " ← cita"
            snippet = " ".join(src["text"].split()[:28])
            details.append(f"{n}. p.{src['page']} `{item['passage_id']}`{marca}: {snippet}")
        details.append("")
    lines.extend(
        [
            "",
            f"Aciertos: **{hits}/{supported}** preguntas con soporte cuyo pasaje aparece entre los 5 devueltos.",
            "",
            "Las dos preguntas de fuera del curso no tienen pasaje esperado. Los pasajes que salen existen en el corpus; no son la respuesta.",
            "",
        ]
    )
    lines.extend(details)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"aciertos {hits}/{supported} -> {OUT}")


def main() -> None:
    LECTURA.mkdir(parents=True, exist_ok=True)
    rows = load_questions()
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in CORPUS.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    check_citas(rows, corpus)
    vectors = embed(rows)
    cand = candidates(vectors)
    filtered = filter_facts(rows, cand)
    ranked = rank(rows, vectors, cand, filtered)
    write_report(rows, corpus, ranked)


if __name__ == "__main__":
    main()
