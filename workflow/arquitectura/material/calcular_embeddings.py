#!/usr/bin/env python3
"""Vectores de pasajes, frases y triples con gemini-embedding-001.

NV-Embed-v2 no corre en esta máquina (sin GPU). El umbral de sinonimia no se toca aquí.
"""

import json
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import config
from credencial_gcp import access_token

ROOT = Path(__file__).resolve().parent
CORPUS = ROOT / "extraido" / "corpus-grafo.jsonl"
OPENIE = ROOT / "extraido" / "openie-corpus.json"
PARTIAL = ROOT / "extraido" / "embeddings-parcial.jsonl"
OUT = ROOT / "extraido" / "embeddings.json"
MODEL = config.MODELO_EMBED
URL = (
    f"https://us-central1-aiplatform.googleapis.com/v1/projects/{config.PROYECTO}/"
    f"locations/us-central1/publishers/google/models/{config.MODELO_EMBED}:predict"
)
BATCH = 16


def token() -> str:
    return access_token()


def embed_batch(access: str, texts: list[str]) -> tuple[str, list[list[float]]]:
    body = {
        "instances": [
            {"content": text[:8000], "task_type": "RETRIEVAL_DOCUMENT"} for text in texts
        ],
        "parameters": {"outputDimensionality": config.DIMENSIONES},
    }
    delay = 4
    for _ in range(6):
        req = urllib.request.Request(
            URL,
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
                data = json.loads(resp.read().decode())
            vectors = [pred["embeddings"]["values"] for pred in data["predictions"]]
            return access, vectors
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode()[:300]
            if exc.code not in (429, 500, 503) and "UNAUTHENTICATED" not in detail:
                raise SystemExit(f"HTTP {exc.code}: {detail}") from exc
        except (TimeoutError, urllib.error.URLError):
            pass
        time.sleep(delay)
        delay = min(delay * 2, 40)
        access = token()
    raise SystemExit("reintentos de embeddings agotados")


def jobs() -> list[tuple[str, str, str]]:
    corpus = {
        row["id"]: row
        for row in (json.loads(ln) for ln in CORPUS.read_text(encoding="utf-8").splitlines() if ln.strip())
    }
    items = json.loads(OPENIE.read_text(encoding="utf-8"))["items"]
    out = []
    for item in items:
        row = corpus[item["id"]]
        out.append(("passage", item["id"], f"{row['title']}\n{row['text']}"))
        if not item["ok"]:
            continue
        for name in {tri[0] for tri in item["triples"]} | {tri[2] for tri in item["triples"]}:
            out.append(("entity", name, name))
        for n, tri in enumerate(item["triples"]):
            out.append(("fact", f"{item['id']}#{n}", str(tri)))
    # Una frase se codifica una sola vez.
    seen = set()
    unique = []
    for kind, key, text in out:
        mark = (kind, key)
        if mark in seen:
            continue
        seen.add(mark)
        unique.append((kind, key, text))
    return unique


def main() -> None:
    done = {}
    if PARTIAL.is_file():
        for ln in PARTIAL.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                row = json.loads(ln)
                done[(row["kind"], row["key"])] = row["values"]
    pending = [job for job in jobs() if (job[0], job[1]) not in done]
    access = token()
    with PARTIAL.open("a", encoding="utf-8") as fh:
        for i in range(0, len(pending), BATCH):
            chunk = pending[i : i + BATCH]
            access, vectors = embed_batch(access, [text for _, _, text in chunk])
            for (kind, key, _), vec in zip(chunk, vectors):
                done[(kind, key)] = vec
                fh.write(json.dumps({"kind": kind, "key": key, "values": vec}, ensure_ascii=False) + "\n")
            fh.flush()
            print(f"embeddings {len(done)}", flush=True)
            time.sleep(0.4)
    payload = {"model": MODEL, "passage": {}, "entity": {}, "fact": {}}
    for (kind, key), vec in done.items():
        norma = sum(float(x) * float(x) for x in vec) ** 0.5 or 1.0
        payload[kind][key] = [float(x) / norma for x in vec]
    for kind in ("passage", "entity", "fact"):
        payload[kind] = {key: payload[kind][key] for key in sorted(payload[kind])}
    OUT.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"pasajes {len(payload['passage'])} frases {len(payload['entity'])} triples {len(payload['fact'])}")


if __name__ == "__main__":
    main()
