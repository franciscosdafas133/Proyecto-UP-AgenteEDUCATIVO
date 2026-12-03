#!/usr/bin/env python3
"""Corta el texto extraído en pasajes título + cuerpo, sin reescribir con un LLM."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAGES = ROOT / "extraido" / "paginas.jsonl"
OUT = ROOT / "extraido" / "pasajes.jsonl"

MIN_WORDS = 80
MAX_WORDS = 280
DOC = "material-nivelacion-2026-1"


def words(text: str) -> list[str]:
    return re.findall(r"\S+", text)


def is_toc(text: str) -> bool:
    head = text[:400]
    dots = text.count("…") + text.count("...") + len(re.findall(r"\.{4,}", text))
    return "CONTENIDO" in head and dots >= 3


def clean(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def paragraphs(text: str) -> list[str]:
    parts = re.split(r"\n\s*\n", text)
    if len(parts) == 1:
        parts = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return [p.strip() for p in parts if p.strip()]


def title_of(chunk: str, page: int) -> str:
    """Usa un encabezado real. Si no hay, no antepone el nombre del curso."""

    lineas = [ln.strip() for ln in chunk.split("\n") if ln.strip()]
    for linea in lineas[:3]:
        if 8 <= len(linea) <= 90 and not linea.endswith(".") and len(words(linea)) <= 14:
            return linea
        if linea.isupper() and 8 <= len(linea) <= 90:
            return linea
    return f"Página {page}"


def chunks_of(text: str) -> list[str]:
    buf: list[str] = []
    count = 0
    out: list[str] = []
    for para in paragraphs(text):
        n = len(words(para))
        if count and count + n > MAX_WORDS:
            out.append("\n\n".join(buf))
            buf, count = [], 0
        if n > MAX_WORDS:
            if buf:
                out.append("\n\n".join(buf))
                buf, count = [], 0
            sentence = re.split(r"(?<=[.!?])\s+", para)
            piece: list[str] = []
            pc = 0
            for sent in sentence:
                sn = len(words(sent))
                if piece and pc + sn > MAX_WORDS:
                    out.append(" ".join(piece))
                    piece, pc = [], 0
                piece.append(sent)
                pc += sn
            if piece:
                buf, count = [" ".join(piece)], pc
            continue
        buf.append(para)
        count += n
    if buf:
        out.append("\n\n".join(buf))
    return out


def motivos_descarte(rows: list[dict]) -> list[dict]:
    """Páginas que no producen pasaje, con el motivo. No reescribe el corpus."""

    descartadas = []
    for row in rows:
        page = row["page"]
        text = clean(row.get("text") or "")
        nwords = len(words(text))
        if not text:
            descartadas.append({"page": page, "motivo": "vacia", "palabras": 0})
            continue
        if is_toc(text):
            descartadas.append({"page": page, "motivo": "indice", "palabras": nwords})
            continue
        if nwords < 40:
            descartadas.append({"page": page, "motivo": "poco_texto", "palabras": nwords})
            continue
        if not any(len(words(chunk)) >= MIN_WORDS for chunk in chunks_of(text)):
            descartadas.append({"page": page, "motivo": "trozos_cortos", "palabras": nwords})
    return descartadas


def main() -> None:
    rows = []
    for line in PAGES.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    passages = []
    n = 0
    for row in rows:
        page = row["page"]
        text = clean(row["text"])
        if is_toc(text) or len(words(text)) < 40:
            continue
        for chunk in chunks_of(text):
            nwords = len(words(chunk))
            if nwords < MIN_WORDS:
                continue
            n += 1
            passages.append(
                {
                    "id": f"{DOC}:p{page}:{n:04d}",
                    "title": title_of(chunk, page),
                    "text": chunk,
                    "page": page,
                    "words": nwords,
                    "source_id": f"{DOC}#p{page}",
                }
            )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as fh:
        for item in passages:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"{len(passages)} pasajes -> {OUT}")
    descartes = ROOT / "extraido" / "paginas-descartadas.json"
    descartes.write_text(
        json.dumps(
            {
                "ocr": "no",
                "motivo_ocr": "Hay capa de texto o la página está vacía. No son lecciones en imagen.",
                "paginas": motivos_descarte(rows),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    if "--solo-descartes" in sys.argv:
        filas = [json.loads(ln) for ln in PAGES.read_text(encoding="utf-8").splitlines() if ln.strip()]
        salida = ROOT / "extraido" / "paginas-descartadas.json"
        paginas = motivos_descarte(filas)
        salida.write_text(
            json.dumps(
                {
                    "ocr": "no",
                    "motivo_ocr": "Hay capa de texto o la página está vacía. No son lecciones en imagen.",
                    "paginas": paginas,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"descartadas {len(paginas)}")
    else:
        main()
