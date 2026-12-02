#!/usr/bin/env python3
"""Arma aristas de relación y de contexto a partir del OpenIE unido."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OPENIE = ROOT / "extraido" / "openie-corpus.json"
REL = ROOT / "extraido" / "aristas-relacion.json"
CTX = ROOT / "extraido" / "aristas-contexto.json"


def main() -> None:
    items = json.loads(OPENIE.read_text(encoding="utf-8"))["items"]
    entities: dict[str, dict] = {}
    relations = []
    passages = []
    contexts = []
    for item in items:
        passages.append(
            {
                "id": item["id"],
                "kind": "passage",
                "source_id": item["source_id"],
                "page": item["page"],
            }
        )
        seen = set()
        if not item["ok"]:
            continue
        for tri in item["triples"]:
            sub, pred, obj = tri
            for name in (sub, obj):
                if name not in entities:
                    entities[name] = {"id": name, "kind": "entity", "name": name}
                seen.add(name)
            relations.append(
                {
                    "kind": "relation",
                    "source": sub,
                    "target": obj,
                    "predicate": pred,
                    "passage_id": item["id"],
                }
            )
        for name in seen:
            contexts.append(
                {
                    "kind": "context",
                    "source": item["id"],
                    "target": name,
                    "passage_id": item["id"],
                }
            )
    REL.write_text(
        json.dumps(
            {"paso_paper": "relacion", "nodes": list(entities.values()), "edges": relations},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    CTX.write_text(
        json.dumps(
            {
                "paso_paper": "contexto",
                "nodes": passages + list(entities.values()),
                "edges": contexts,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"frases {len(entities)} relaciones {len(relations)} contextos {len(contexts)}")


if __name__ == "__main__":
    main()
