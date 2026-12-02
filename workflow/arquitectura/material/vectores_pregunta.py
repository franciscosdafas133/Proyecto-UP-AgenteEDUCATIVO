#!/usr/bin/env python3
"""Dos vectores por pregunta, con las instrucciones de enlace en español."""

import json
import time
from pathlib import Path

#!/usr/bin/env python3
"""Dos vectores por pregunta, con las instrucciones de enlace en español."""

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from calcular_embeddings import URL, token

ROOT = Path(__file__).resolve().parent
PREG = ROOT / "extraido" / "preguntas.jsonl"
OUT = ROOT / "extraido" / "vectores-pregunta.json"
HECHO = "Dada una pregunta, recupera hechos en tripletes relevantes que coincidan con esta pregunta."
PASAJE = "Dada una pregunta, recupera documentos relevantes que mejor respondan a la pregunta."


def embed_query(access: str, texts: list[str]) -> tuple[str, list[list[float]]]:
    body = {
        "instances": [{"content": text[:8000], "task_type": "RETRIEVAL_QUERY"} for text in texts],
        "parameters": {"outputDimensionality": 768},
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
            return access, [pred["embeddings"]["values"] for pred in data["predictions"]]
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode()[:300]
            if exc.code not in (429, 500, 503) and "UNAUTHENTICATED" not in detail:
                raise SystemExit(f"HTTP {exc.code}: {detail}") from exc
        except (TimeoutError, urllib.error.URLError):
            pass
        time.sleep(delay)
        delay = min(delay * 2, 40)
        access = token()
    raise SystemExit("reintentos de la pregunta agotados")

ROOT = Path(__file__).resolve().parent
PREG = ROOT / "extraido" / "preguntas.jsonl"
OUT = ROOT / "extraido" / "vectores-pregunta.json"
HECHO = "Dada una pregunta, recupera hechos en tripletes relevantes que coincidan con esta pregunta."
PASAJE = "Dada una pregunta, recupera documentos relevantes que mejor respondan a la pregunta."


def main() -> None:
    rows = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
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
    OUT.write_text(
        json.dumps({"model": "gemini-embedding-001", "items": items}, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"vectores {len(items)}")


if __name__ == "__main__":
    main()
