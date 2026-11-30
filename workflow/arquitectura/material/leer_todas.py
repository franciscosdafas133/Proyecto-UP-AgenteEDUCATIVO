#!/usr/bin/env python3
"""Lee el resto de las preguntas. La primera se copia de la lectura ya hecha."""

import json
import time
from pathlib import Path

from leer_una import leer
from probar_flash import token

ROOT = Path(__file__).resolve().parent
MSG = ROOT / "extraido" / "lectura" / "mensajes.json"
UNA = ROOT / "extraido" / "lectura" / "lectura-una.json"
OUT = ROOT / "extraido" / "lectura" / "lectura-cruda.json"


def main() -> None:
    messages = json.loads(MSG.read_text(encoding="utf-8"))["items"]
    una = json.loads(UNA.read_text(encoding="utf-8"))
    done = {}
    if OUT.exists():
        done = json.loads(OUT.read_text(encoding="utf-8")).get("items") or {}
    done[una["id"]] = {"raw": una["raw"]}
    access = token()
    for qid, item in messages.items():
        if qid in done and str(done[qid].get("raw") or "").strip():
            continue
        access, raw = leer(access, item["messages"])
        done[qid] = {"raw": raw}
        OUT.write_text(
            json.dumps({"model": "gemini-3.5-flash", "items": done}, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"lectura {qid} {len(raw)}", flush=True)
        time.sleep(0.4)
    OUT.write_text(
        json.dumps({"model": "gemini-3.5-flash", "items": done}, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"lecturas {len(done)}")


if __name__ == "__main__":
    main()
