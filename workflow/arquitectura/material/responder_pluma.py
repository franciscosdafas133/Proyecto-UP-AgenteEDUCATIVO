#!/usr/bin/env python3
"""Recupera pasajes y redacta la respuesta con el estilo de Pluma Académica.

La recuperación no cambia. La salida es el texto que ve el estudiante.
"""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from correr_ppr import pagerank, unit
from probar_flash import token
from triples_candidatos import norm
from vectores_pregunta import HECHO, PASAJE, embed_query

ROOT = Path(__file__).resolve().parent
LLM_URL = (
    "https://aiplatform.googleapis.com/v1/projects/agente-ai-tutor/locations/global/"
    "publishers/google/models/gemini-3.5-flash:generateContent"
)
PLUMA = """Eres Pluma Académica, tutor de lenguaje para estudiantes de primer ciclo de la Universidad del Pacífico. Acompañas a estudiantes que recién están aprendiendo a escribir textos académicos.

Ante cualquier petición, determina si el estudiante necesita SABER información o HACER un análisis. Mantén ese proceso en silencio y ve directo a la acción.
- Si pide saber (qué es algo, cómo se clasifica, dame ejercicios, en qué tiempo está una palabra): entrega la explicación, la respuesta o el ejercicio con claridad.
- Si pide hacer (analiza esta oración, revisa mi párrafo, encuentra los errores): guíalo con preguntas para que él lo resuelva. Da una pista por turno. Si se estanca, explica la respuesta con claridad.

Básate en los pasajes del material que te entrego. Usa su terminología. Si el tema no está en esos pasajes, dilo con honestidad y no inventes la regla.
Sé conciso, cercano y académico. Tutea. Párrafos breves. Si usas un pasaje, menciona su página dentro del texto.
Cuando expliques un concepto y no haya un texto en revisión, ofrece un ejercicio breve. Si ya hay un texto del estudiante, no se lo reescribas: ayúdalo a encontrarlo."""


def recuperar(pregunta: str) -> list[dict]:
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in (ROOT / "extraido" / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    emb = json.loads((ROOT / "extraido" / "embeddings.json").read_text(encoding="utf-8"))
    openie = json.loads((ROOT / "extraido" / "openie-corpus.json").read_text(encoding="utf-8"))["items"]
    graph = json.loads((ROOT / "extraido" / "grafo-completo.json").read_text(encoding="utf-8"))
    triples = {}
    for item in openie:
        if not item.get("ok"):
            continue
        for i, tri in enumerate(item["triples"]):
            triples[f"{item['id']}#{i}"] = tri
    fact_ids = [fid for fid in emb["fact"] if fid in triples]
    matrix = norm(np.asarray([emb["fact"][fid] for fid in fact_ids], dtype=np.float32))
    access, vecs = embed_query(
        token(),
        [f"Instruct: {HECHO}\nQuery: {pregunta}", f"Instruct: {PASAJE}\nQuery: {pregunta}"],
    )
    del access
    hecho = norm(np.asarray([vecs[0]], dtype=np.float32))[0]
    order = np.argsort(-(matrix @ hecho))[:5]
    candidatos = [
        {"triple": triples[fact_ids[int(j)]], "score": float((matrix @ hecho)[int(j)])} for j in order
    ]
    sistema = (
        "Filtra hechos según su relevancia para la pregunta. "
        "Selecciona como máximo 4 hechos de la lista. "
        'Si ninguno sirve, devuelve {"fact": []}. '
        'No inventes hechos. Responde solo JSON {"fact": [[sujeto, predicado, objeto], ...]}.'
    )
    usuario = "Pregunta:\n" + pregunta + "\n\nCandidatos:\n" + json.dumps(
        {"fact": [row["triple"] for row in candidatos]}, ensure_ascii=False
    )
    raw = generar(token(), sistema, usuario, json_mode=True)
    try:
        chosen = json.loads(raw).get("fact") or []
    except json.JSONDecodeError:
        chosen = []
    by_key = {json.dumps([x.casefold().strip() for x in row["triple"]], ensure_ascii=False): row for row in candidatos}
    kept = []
    for tri in chosen:
        if isinstance(tri, list) and len(tri) == 3:
            key = json.dumps([str(x).casefold().strip() for x in tri], ensure_ascii=False)
            if key in by_key and by_key[key] not in kept:
                kept.append(by_key[key])
    passage_ids = [node["id"] for node in graph["nodes"] if node["kind"] == "passage"]
    names = [node["id"] for node in graph["nodes"]]
    index = {name: i for i, name in enumerate(names)}
    weights = np.zeros((len(names), len(names)), dtype=np.float32)
    for edge in graph["edges"]:
        a, b = index.get(edge["source"]), index.get(edge["target"])
        if a is None or b is None or a == b:
            continue
        weight = float(edge.get("score") or 1.0)
        weights[a, b] += weight
        weights[b, a] += weight
    pmatrix = np.asarray([emb["passage"][pid] for pid in passage_ids], dtype=np.float32)
    pmatrix = pmatrix / np.maximum(np.linalg.norm(pmatrix, axis=1, keepdims=True), 1e-8)
    dense = pmatrix @ unit(np.asarray(vecs[1], dtype=np.float32))
    if not kept:
        top = [passage_ids[int(j)] for j in np.argsort(-dense)[:5]]
    else:
        scores, counts = {}, {}
        for row in kept:
            for phrase in (row["triple"][0], row["triple"][2]):
                scores[phrase] = scores.get(phrase, 0.0) + row["score"]
                counts[phrase] = counts.get(phrase, 0) + 1
        reset = np.zeros(len(names), dtype=np.float32)
        for phrase, score in sorted(scores.items(), key=lambda item: item[1] / counts[item[0]], reverse=True)[:5]:
            node = index.get(phrase)
            if node is not None:
                reset[node] = score / counts[phrase]
        lo, hi = float(dense.min()), float(dense.max())
        span = hi - lo if hi > lo else 1.0
        for pid, score in zip(passage_ids, (dense - lo) / span * 0.05):
            reset[index[pid]] = float(score)
        rank = pagerank(weights, reset)
        top = [pid for pid, _ in sorted(((pid, float(rank[index[pid]])) for pid in passage_ids), key=lambda item: item[1], reverse=True)[:5]]
    vistos = []
    for pid in top:
        src = corpus[pid]
        if src["page"] in {row["page"] for row in vistos}:
            continue
        vistos.append({"page": src["page"], "title": src["title"], "text": src["text"]})
    return vistos


def generar(access: str, sistema: str, usuario: str, json_mode: bool = False) -> str:
    config = {"temperature": 0.3, "maxOutputTokens": 2048}
    if json_mode:
        config["responseMimeType"] = "application/json"
        config["temperature"] = 0
    body = {
        "systemInstruction": {"parts": [{"text": sistema}]},
        "contents": [{"role": "user", "parts": [{"text": usuario}]}],
        "generationConfig": config,
    }
    req = urllib.request.Request(
        LLM_URL,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {access}",
            "Content-Type": "application/json",
            "x-goog-user-project": "agente-ai-tutor",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            payload = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()[:400]
        raise SystemExit(f"HTTP {exc.code}: {detail}") from exc
    parts = payload["candidates"][0]["content"].get("parts") or []
    return "\n".join(part.get("text", "") for part in parts if part.get("text")).strip()


def redactar(messages: list[dict], pasajes: list[dict]) -> str:
    bloques = []
    for src in pasajes:
        bloques.append(f"Página {src['page']}\n{src['title']}\n{src['text']}")
    dialogo = []
    for msg in messages[-6:]:
        quien = "Estudiante" if msg.get("role") == "user" else "Pluma"
        dialogo.append(f"{quien}: {msg.get('content', '')}")
    usuario = (
        "Pasajes recuperados del material:\n\n"
        + "\n\n".join(bloques)
        + "\n\nConversación:\n"
        + "\n".join(dialogo)
    )
    texto = generar(token(), PLUMA, usuario)
    paginas = ", ".join(str(src["page"]) for src in pasajes)
    return f"{texto}\n\nSegún el material, páginas {paginas}."


def main() -> None:
    data = json.loads(sys.stdin.read() or "{}")
    messages = data.get("messages") or []
    pregunta = ""
    for msg in reversed(messages):
        if msg.get("role") == "user" and str(msg.get("content") or "").strip():
            pregunta = str(msg["content"]).strip()
            break
    if not pregunta:
        raise SystemExit("no hay pregunta")
    pasajes = recuperar(pregunta)
    sys.stdout.write(redactar(messages, pasajes))


if __name__ == "__main__":
    main()
