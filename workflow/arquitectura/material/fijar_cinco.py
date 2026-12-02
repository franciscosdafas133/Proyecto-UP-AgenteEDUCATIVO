#!/usr/bin/env python3
"""Los cinco pasajes de qa_top_k, en el orden del ranking."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
PPR = ROOT / "extraido" / "lectura" / "ppr.json"
OUT = ROOT / "extraido" / "lectura" / "pasajes-cinco.json"


def main() -> None:
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    ranking = json.loads(PPR.read_text(encoding="utf-8"))["items"]
    items = {
        row["id"]: [hit["passage_id"] for hit in ranking[row["id"]]["ranking"][:5]]
        for row in questions
    }
    OUT.write_text(
        json.dumps({"qa_top_k": 5, "items": items}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"cinco pasajes {len(items)}")


if __name__ == "__main__":
    main()
