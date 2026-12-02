#!/usr/bin/env python3
"""Antepone el sistema y el ejemplo de rag_qa_curso, sin cambiarlos."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CINCO = ROOT / "extraido" / "lectura" / "pasajes-cinco.json"
PROMPTS = ROOT / "extraido" / "lectura" / "prompt-usuario.json"
PLANTILLA = (
    ROOT.parent
    / "adaptacion-espanol"
    / "hipporag"
    / "src"
    / "hipporag"
    / "prompts"
    / "templates"
    / "rag_qa_curso.py"
)
OUT = ROOT / "extraido" / "lectura" / "mensajes.json"


def main() -> None:
    cinco = json.loads(CINCO.read_text(encoding="utf-8"))["items"]
    prompts = json.loads(PROMPTS.read_text(encoding="utf-8"))["items"]
    ns: dict = {}
    exec(PLANTILLA.read_text(encoding="utf-8"), ns)
    items = {}
    for qid, prompt in prompts.items():
        items[qid] = {
            "pasajes": cinco[qid],
            "messages": [
                {"role": "system", "content": ns["rag_qa_system"]},
                {"role": "user", "content": ns["one_shot_rag_qa_input"]},
                {"role": "assistant", "content": ns["one_shot_rag_qa_output"]},
                {"role": "user", "content": prompt},
            ],
        }
    OUT.write_text(
        json.dumps({"qa_top_k": 5, "plantilla": "rag_qa_curso", "items": items}, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"mensajes {len(items)}")


if __name__ == "__main__":
    main()
