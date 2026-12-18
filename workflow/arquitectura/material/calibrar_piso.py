#!/usr/bin/env python3
"""Pisos de parecido del flujo nuevo, para el índice actual (T4 de documentacion/arquitectura-nueva/tareas.md).

Embebe las preguntas del banco con el modelo del índice y escribe en extraido/embeddings-meta.json:
  piso = la pregunta del curso más baja − 0,05 (bajo esto, nada del manual se parece).
Sobre el piso decide PLUMA leyendo las páginas ([SIN_SOPORTE] si no responden).
Si los metadatos describen otro índice, primero los reescribe (indice_meta.py --escribir).

Costo: unas 70 frases cortas a embeddings (menos de 0,001 $ con text-embedding-3-large).

    python3 calibrar_piso.py           # muestra y escribe
    python3 calibrar_piso.py --ver     # solo muestra
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

import config
import responder_pluma as RP

ROOT = Path(__file__).resolve().parent
META = ROOT / "extraido" / "embeddings-meta.json"
FUERA_EXTRA = ["explícame la mitosis", "¿Cómo funciona la fotosíntesis?", "¿Quién ganó el mundial de 2022?",
               "receta de lomo saltado", "¿Qué es una derivada?", "¿qué es una célula según el material?",
               "dame la definición de átomo", "¿cómo se conjuga to be en inglés?"]


def preguntas() -> tuple[list[str], list[str]]:
    dentro, fuera = [], list(FUERA_EXTRA)
    for nombre, campo in (("preguntas.jsonl", "pregunta"), ("eval/preguntas-v1.jsonl", "consulta"), ("eval/preguntas-v2.jsonl", "consulta")):
        for linea in (ROOT / "extraido" / nombre).read_text(encoding="utf-8").splitlines():
            if linea.strip():
                fila = json.loads(linea)
                (fuera if fila.get("sin_soporte") else dentro).append(fila[campo])
    return list(dict.fromkeys(dentro)), list(dict.fromkeys(fuera))


def main() -> int:
    meta = json.loads(META.read_text(encoding="utf-8")) if META.is_file() else {}
    if meta.get("modelo") != config.MODELO_EMBED and "--ver" not in sys.argv:
        subprocess.run([sys.executable, str(ROOT / "indice_meta.py"), "--escribir"], check=True, cwd=ROOT)
        meta = json.loads(META.read_text(encoding="utf-8"))
    dentro, fuera = preguntas()
    base = RP.indice()
    vecs = np.asarray(RP.embeber(dentro + fuera), dtype=np.float32)
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    mejor = (vecs @ base["pmatrix"].T).max(axis=1)
    d, f = np.sort(mejor[: len(dentro)]), np.sort(mejor[len(dentro):])
    piso = round(float(d[0]) - 0.05, 3)
    print(f"{config.MODELO_EMBED}: curso {len(d)} (mín {d[0]:.3f}) · fuera {len(f)} (máx {f[-1]:.3f})")
    print(f"piso = {piso} · fuera sobre el piso (los decide PLUMA leyendo): {int((f >= piso).sum())}")
    if "--ver" in sys.argv:
        return 0
    meta.pop("piso_alto", None)
    meta.update({"piso": piso, "piso_calibrado": {"curso": len(d), "fuera": len(f),
                 "curso_min": round(float(d[0]), 3), "fuera_max": round(float(f[-1]), 3)}})
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"escrito en {META.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
