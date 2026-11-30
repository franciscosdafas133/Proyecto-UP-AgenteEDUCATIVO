#!/usr/bin/env python3
"""Aristas de sinonimia solo entre frases con similitud >= 0.8."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "extraido" / "aristas-sinonimia.json"


def main() -> None:
    data = json.loads(PATH.read_text(encoding="utf-8"))
    assert data["umbral"] == 0.8
    assert data["directed"] is False
    nodes = set(data["entity_ids"])
    assert data["edges"]
    for edge in data["edges"]:
        assert edge["kind"] == "synonymy"
        assert edge["source"] in nodes and edge["target"] in nodes
        assert edge["source"] != edge["target"]
        assert float(edge["score"]) >= 0.8
    print(f"sinonimia: {len(data['edges'])} aristas con umbral 0.8")


if __name__ == "__main__":
    main()
