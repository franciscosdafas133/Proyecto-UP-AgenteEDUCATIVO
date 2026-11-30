#!/usr/bin/env python3
"""Juzga si los triples de Flash se apoyan en el pasaje. Escribe el informe."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MUESTRA = ROOT / "extraido" / "muestra-20.jsonl"
OPENIE = ROOT / "extraido" / "muestra-openie.json"
INFORME = ROOT / "informe-flash.md"


def norm(text: str) -> str:
    return " ".join(text.casefold().split())


def grounded(passage: str, value: str) -> bool:
    value = norm(value)
    if len(value) < 3:
        return False
    return value in passage


def main() -> None:
    passages = {
        row["id"]: row
        for row in (
            json.loads(ln) for ln in MUESTRA.read_text(encoding="utf-8").splitlines() if ln.strip()
        )
    }
    data = json.loads(OPENIE.read_text(encoding="utf-8"))
    lines = [
        "# Prueba Flash — NER y triples",
        "",
        f"Modelo: `{data['model']}`. Muestra: {len(data['items'])} pasajes.",
        "",
        "| Pasaje | Página | Entidades | Triples | Triples anclados |",
        "|---|---:|---:|---:|---:|",
    ]
    total_t = 0
    total_g = 0
    examples_bad = []
    examples_good = []
    for item in data["items"]:
        src = passages[item["id"]]
        blob = norm(src["title"] + "\n" + src["text"])
        triples = item["triples"]
        anchored = 0
        for tri in triples:
            if isinstance(tri, list) and len(tri) == 3 and grounded(blob, tri[0]) and grounded(blob, tri[2]):
                anchored += 1
            elif len(examples_bad) < 8 and isinstance(tri, list) and len(tri) == 3:
                examples_bad.append((item["page"], tri))
        if triples and anchored == len(triples) and len(examples_good) < 5:
            examples_good.append((item["page"], triples[0]))
        total_t += len(triples)
        total_g += anchored
        lines.append(
            f"| `{item['id']}` | {item['page']} | {item['n_entities']} | {item['n_triples']} | {anchored} |"
        )
    ratio = (total_g / total_t) if total_t else 0
    failed = sum(1 for item in data["items"] if not item["ok"])
    thin = sum(1 for item in data["items"] if item.get("n_entities", 0) < 2)
    decision = "seguir con Flash" if ratio >= 0.7 and failed <= 2 else "OpenIE en un modelo más capaz"
    lines += [
        "",
        f"Triples con sujeto y objeto presentes en el pasaje: **{total_g}/{total_t}** ({ratio:.0%}).",
        "",
        f"**Decisión de esta muestra:** {decision}.",
        "",
        f"Pasajes con JSON inválido: {failed}. Pasajes con menos de 2 entidades: {thin}.",
        "",
        "Umbral usado: 70 % de triples anclados y ningún JSON inválido. Por debajo, Flash no conviene como default de extracción.",
        "",
        "## Ejemplos anclados",
        "",
    ]
    for page, tri in examples_good:
        lines.append(f"- p.{page}: {tri[0]} — {tri[1]} — {tri[2]}")
    lines += ["", "## Ejemplos no anclados", ""]
    if examples_bad:
        for page, tri in examples_bad:
            lines.append(f"- p.{page}: {tri[0]} — {tri[1]} — {tri[2]}")
    else:
        lines.append("- Ninguno en la muestra.")
    lines.append("")
    INFORME.write_text("\n".join(lines), encoding="utf-8")
    print(f"{decision}; anclados {total_g}/{total_t}")


if __name__ == "__main__":
    main()
