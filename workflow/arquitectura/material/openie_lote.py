#!/usr/bin/env python3
"""OpenIE de un rango 1-based del corpus. Guarda openie-lote-INICIO-FIN.json."""

import json
import sys
import time
import urllib.error
from pathlib import Path

from probar_flash import MODEL, generate, parse_json, token

ROOT = Path(__file__).resolve().parent
CORPUS = ROOT / "extraido" / "corpus-grafo.jsonl"


def call(access: str, system: str, user: str) -> tuple[str, str]:
    delay = 4
    for _ in range(5):
        try:
            return access, generate(access, system, user)
        except (TimeoutError, OSError):
            time.sleep(delay)
            delay = min(delay * 2, 40)
            access = token()
        except SystemExit as exc:
            text = str(exc)
            if "429" not in text and "401" not in text and "UNAUTHENTICATED" not in text:
                raise
            time.sleep(delay)
            delay = min(delay * 2, 40)
            access = token()
    raise SystemExit("reintentos agotados")


def one(access: str, passage: str) -> tuple[str, list, list]:
    access, ner_raw = call(
        access,
        "Tu tarea es extraer entidades nombradas del párrafo dado. "
        'Responde solo con un objeto JSON {"named_entities": ["entidad", ...]}. '
        "No inventes entidades que no estén en el párrafo.",
        passage,
    )
    entities = [e for e in (parse_json(ner_raw).get("named_entities") or []) if isinstance(e, str)]
    access, tri_raw = call(
        access,
        "Tu tarea es construir triples a partir del párrafo y de la lista de entidades. "
        'Responde solo con un objeto JSON {"triples": [["sujeto", "relación", "objeto"], ...]}. '
        "Cada triple usa texto del párrafo. No inventes hechos.\n"
        "Ejemplo: del párrafo «La oración simple presenta un solo verbo conjugado.» "
        'sale {"triples": [["oración simple", "presenta", "un solo verbo conjugado"]]}.',
        "Párrafo:\n```\n" + passage + "\n```\n\n" + json.dumps({"named_entities": entities}, ensure_ascii=False),
    )
    triples = parse_json(tri_raw).get("triples") or []
    return access, entities, triples


def main() -> None:
    start, end = int(sys.argv[1]), int(sys.argv[2])
    corpus = [json.loads(ln) for ln in CORPUS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    slice_rows = corpus[start - 1 : end]
    out = ROOT / "extraido" / f"openie-lote-{start}-{end}.json"
    done = {}
    if out.is_file():
        prev = json.loads(out.read_text(encoding="utf-8"))
        done = {item["id"]: item for item in prev.get("items") or [] if item.get("ok")}
    access = token()
    items = []
    for i, row in enumerate(slice_rows, start=start):
        if row["id"] in done:
            items.append(done[row["id"]])
            print(f"{i} {row['id']} ya listo", flush=True)
        else:
            passage = f"{row['title']}\n{row['text']}"
            item = {"id": row["id"], "page": row["page"], "source_id": row["source_id"]}
            try:
                access, entities, triples = one(access, passage)
                item.update({"ok": True, "named_entities": entities, "triples": triples})
                print(f"{i} {row['id']} entidades={len(entities)} triples={len(triples)}", flush=True)
            except (json.JSONDecodeError, KeyError, ValueError, urllib.error.URLError, TimeoutError, OSError, SystemExit) as exc:
                item.update({"ok": False, "error": str(exc)[:400], "named_entities": [], "triples": []})
                print(f"{i} {row['id']} fallo {exc}", flush=True)
            items.append(item)
            time.sleep(1.5)
        out.write_text(
            json.dumps({"model": MODEL, "rango": [start, end], "items": items}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    ok = sum(1 for item in items if item["ok"])
    print(f"lote {start}-{end}: {ok}/{len(items)}")


if __name__ == "__main__":
    main()
