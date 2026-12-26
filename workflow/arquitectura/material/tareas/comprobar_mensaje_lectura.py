#!/usr/bin/env python3
"""El mensaje de lectura lleva la plantilla en español y solo los cinco pasajes recuperados."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
PPR = ROOT / "extraido" / "lectura" / "ppr.json"
CORPUS = ROOT / "extraido" / "2026-1" / "corpus-grafo.jsonl"
OUT = ROOT / "extraido" / "lectura" / "mensajes.json"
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


def main() -> None:
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    ranking = json.loads(PPR.read_text(encoding="utf-8"))["items"]
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in CORPUS.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    data = json.loads(OUT.read_text(encoding="utf-8"))
    ns: dict = {}
    exec(PLANTILLA.read_text(encoding="utf-8"), ns)
    assert data["qa_top_k"] == 5
    assert data["plantilla"] == "rag_qa_curso"
    assert set(data["items"]) == {row["id"] for row in questions}
    for row in questions:
        item = data["items"][row["id"]]
        gold = [hit["passage_id"] for hit in ranking[row["id"]]["ranking"][:5]]
        assert item["pasajes"] == gold
        messages = item["messages"]
        assert [msg["role"] for msg in messages] == ["system", "user", "assistant", "user"]
        assert messages[0]["content"] == ns["rag_qa_system"]
        assert messages[1]["content"] == ns["one_shot_rag_qa_input"]
        assert messages[2]["content"] == ns["one_shot_rag_qa_output"]
        prompt = messages[3]["content"]
        assert prompt.endswith("Pensamiento:")
        assert f"Pregunta: {row['pregunta']}\nPensamiento:" in prompt
        assert prompt.count("Título:") == 5
        for pid in gold:
            src = corpus[pid]
            assert f"Título: {src['title']}" in prompt
            assert src["text"] in prompt
        assert "Respuesta:" not in prompt.split("Pensamiento:", 1)[1]
    print(f"mensajes de lectura {len(questions)}")


if __name__ == "__main__":
    main()
