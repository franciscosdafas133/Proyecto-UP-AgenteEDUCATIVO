#!/usr/bin/env python3
"""Lee una sola pregunta, la primera, antes de leer el resto."""

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from probar_flash import URL, token

ROOT = Path(__file__).resolve().parent
MSG = ROOT / "extraido" / "lectura" / "mensajes.json"
OUT = ROOT / "extraido" / "lectura" / "lectura-una.json"


def leer(access: str, messages: list[dict]) -> tuple[str, str]:
    body = {
        "systemInstruction": {"parts": [{"text": messages[0]["content"]}]},
        "contents": [
            {"role": "user", "parts": [{"text": messages[1]["content"]}]},
            {"role": "model", "parts": [{"text": messages[2]["content"]}]},
            {"role": "user", "parts": [{"text": messages[3]["content"]}]},
        ],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 2048},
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
                payload = json.loads(resp.read().decode())
            parts = payload["candidates"][0]["content"].get("parts") or []
            text = "\n".join(part.get("text", "") for part in parts if part.get("text")).strip()
            if text:
                return access, text
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode()[:300]
            if exc.code not in (429, 500, 503) and "UNAUTHENTICATED" not in detail:
                raise SystemExit(f"HTTP {exc.code}: {detail}") from exc
        except (TimeoutError, urllib.error.URLError, OSError, KeyError):
            pass
        time.sleep(delay)
        delay = min(delay * 2, 40)
        access = token()
    raise SystemExit("reintentos de la lectura agotados")


def main() -> None:
    items = json.loads(MSG.read_text(encoding="utf-8"))["items"]
    qid = next(iter(items))
    access, raw = leer(token(), items[qid]["messages"])
    OUT.write_text(
        json.dumps({"model": "gemini-3.5-flash", "id": qid, "raw": raw}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"lectura {qid} {len(raw)} caracteres")


if __name__ == "__main__":
    main()
