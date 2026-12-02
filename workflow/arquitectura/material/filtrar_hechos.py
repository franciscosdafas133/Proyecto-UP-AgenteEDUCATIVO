#!/usr/bin/env python3
"""Filtra como máximo 4 triples por pregunta. Solo puede conservar candidatos."""

import json
from pathlib import Path

from probar_flash import generate, parse_json, token

ROOT = Path(__file__).resolve().parent
CAND = ROOT / "extraido" / "triples-candidatos.json"
PREG = ROOT / "extraido" / "preguntas.jsonl"
OUT = ROOT / "extraido" / "triples-filtrados.json"
SYSTEM = (
    "Filtra hechos según su relevancia para la pregunta. "
    "Selecciona como máximo 4 hechos de la lista. "
    "Si ninguno sirve, devuelve {\"fact\": []}. "
    "No inventes hechos. Responde solo JSON {\"fact\": [[sujeto, predicado, objeto], ...]}."
)


def same(a: list, b: list) -> bool:
    return [x.casefold().strip() for x in a] == [x.casefold().strip() for x in b]


def main() -> None:
    questions = {
        row["id"]: row["pregunta"]
        for row in (json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip())
    }
    candidates = json.loads(CAND.read_text(encoding="utf-8"))["items"]
    access = token()
    items = {}
    for qid, question in questions.items():
        triples = [row["triple"] for row in candidates[qid]["triples"]]
        by_key = {json.dumps([x.casefold().strip() for x in tri], ensure_ascii=False): row["fact_id"] for row, tri in zip(candidates[qid]["triples"], triples)}
        user = "Pregunta:\n" + question + "\n\nCandidatos:\n" + json.dumps({"fact": triples}, ensure_ascii=False)
        raw = generate(access, SYSTEM, user)
        try:
            chosen = parse_json(raw).get("fact") or []
        except json.JSONDecodeError:
            chosen = []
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
        print(f"{qid} {len(kept)}", flush=True)
    OUT.write_text(
        json.dumps({"max_facts": 4, "model": "gemini-3.5-flash", "items": items}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
