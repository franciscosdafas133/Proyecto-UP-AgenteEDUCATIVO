#!/usr/bin/env python3
"""Prueba NER y triples con Gemini Flash sobre la muestra. No indexa el corpus."""

import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

import config
from credencial_gcp import access_token

ROOT = Path(__file__).resolve().parent
MUESTRA = ROOT / "extraido" / "muestra-20.jsonl"
OUT = ROOT / "extraido" / "muestra-openie.json"
PROJECT = config.PROYECTO
MODEL = config.MODELO_LLM_INDICE
URL = (
    "https://aiplatform.googleapis.com/v1/projects/"
    f"{PROJECT}/locations/global/publishers/google/models/{MODEL}:generateContent"
)

NER_SYSTEM = (
    "Tu tarea es extraer entidades nombradas del párrafo dado. "
    "Responde solo con un objeto JSON de la forma "
    '{"named_entities": ["entidad", ...]}. '
    "No inventes entidades que no estén en el párrafo."
)
TRIPLE_SYSTEM = (
    "Tu tarea es construir triples a partir del párrafo y de la lista de entidades. "
    "Responde solo con un objeto JSON de la forma "
    '{"triples": [["sujeto", "relación", "objeto"], ...]}. '
    "Cada triple usa entidades del párrafo. No inventes hechos que el párrafo no diga."
)


def token() -> str:
    return access_token()


def generate(access: str, system: str, user: str) -> str:
    import time

    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": 4096,
            "responseMimeType": "application/json",
        },
    }
    ultimo = ""
    for intento in range(6):
        req = urllib.request.Request(
            URL,
            data=json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {access}",
                "Content-Type": "application/json",
                "x-goog-user-project": PROJECT,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                payload = json.loads(resp.read().decode())
            parts = payload["candidates"][0]["content"]["parts"]
            texts = [p.get("text", "") for p in parts if "text" in p]
            return "\n".join(texts).strip()
        except urllib.error.HTTPError as exc:
            ultimo = exc.read().decode()[:800]
            if exc.code != 429 or intento == 5:
                raise SystemExit(f"HTTP {exc.code} en {MODEL}: {ultimo}") from exc
            time.sleep(8 * (intento + 1))
    raise SystemExit(f"HTTP 429 en {MODEL}: {ultimo}")


def parse_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
        raw = raw.rsplit("```", 1)[0]
    return json.loads(raw)


def main() -> None:
    items = [json.loads(ln) for ln in MUESTRA.read_text(encoding="utf-8").splitlines() if ln.strip()]
    access = token()
    ping_raw = generate(access, "Responde solo con JSON.", '{"eco":"listo"}')
    ping = parse_json(ping_raw)
    (ROOT / "extraido" / "ping-flash.json").write_text(
        json.dumps({"ok": True, "model": MODEL, "reply": json.dumps(ping, ensure_ascii=False)}, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"ping {MODEL} ok")
    results = []
    for item in items:
        passage = f"{item['title']}\n{item['text']}"
        row = {"id": item["id"], "page": item["page"], "title": item["title"]}
        try:
            ner_raw = generate(access, NER_SYSTEM, passage)
            ner = parse_json(ner_raw)
            entities = [e for e in (ner.get("named_entities") or []) if isinstance(e, str)]
            triple_user = (
                "Párrafo:\n```\n"
                + passage
                + "\n```\n\n"
                + json.dumps({"named_entities": entities}, ensure_ascii=False)
            )
            tri_raw = generate(access, TRIPLE_SYSTEM, triple_user)
            triples = parse_json(tri_raw).get("triples") or []
            row.update(
                {
                    "ok": True,
                    "named_entities": entities,
                    "triples": triples,
                    "n_entities": len(entities),
                    "n_triples": len(triples),
                }
            )
        except (urllib.error.URLError, json.JSONDecodeError, KeyError, ValueError) as exc:
            row.update({"ok": False, "error": str(exc)[:500], "named_entities": [], "triples": [], "n_entities": 0, "n_triples": 0})
        results.append(row)
        mark = "ok" if row["ok"] else "fallo"
        print(f"{item['id']} {mark} entidades={row['n_entities']} triples={row['n_triples']}")
    OUT.write_text(
        json.dumps({"model": MODEL, "items": results}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    ok = sum(1 for r in results if r["ok"])
    print(f"{ok}/{len(results)} pasajes con JSON valido -> {OUT}")


if __name__ == "__main__":
    main()
