#!/usr/bin/env python3
"""Distribución del coseno y 100 pares dudosos, sin etiqueta humana."""

import json
import random
from pathlib import Path

import numpy as np

from entidades import PRONOMBRES, clave, conservar

ROOT = Path(__file__).resolve().parent
EXTRA = ROOT / "extraido"
EVAL = EXTRA / "eval"


def main() -> None:
    entidades = json.loads((EXTRA / "embeddings.json").read_text(encoding="utf-8"))["entity"]
    nombres = sorted(entidades)
    matrix = np.asarray([entidades[nombre] for nombre in nombres], dtype=np.float32)
    normas = np.linalg.norm(matrix, axis=1, keepdims=True)
    normas[normas == 0] = 1.0
    matrix = matrix / normas
    rng = random.Random(20261202)
    muestras = []
    for _ in range(2000):
        i, j = rng.sample(range(len(nombres)), 2)
        muestras.append(float(matrix[i] @ matrix[j]))
    muestras.sort()
    dudosos = []
    vistos = set()
    for i in range(len(nombres)):
        orden = np.argpartition(-matrix[i] @ matrix.T, 30)[:30]
        for j in orden:
            if int(j) == i:
                continue
            score = float(matrix[i] @ matrix[int(j)])
            if not 0.75 <= score <= 0.98:
                continue
            par = tuple(sorted((nombres[i], nombres[int(j)])))
            if par in vistos:
                continue
            vistos.add(par)
            dudosos.append({"a": par[0], "b": par[1], "coseno": round(score, 4), "etiqueta": None})
            if len(dudosos) == 100:
                break
        if len(dudosos) == 100:
            break
    largas = [
        {"entidad": nombre, "caracteres": len(nombre), "decision": "conservar", "motivo": "Es un título o una definición del material, no el encabezado repetido."}
        for nombre in nombres
        if len(nombre) > 60
    ]
    pronombres = [
        {"entidad": nombre, "decision": "conservar"}
        for nombre in nombres
        if clave(nombre) in PRONOMBRES and conservar(nombre)
    ]
    (EVAL / "pares-sinonimia.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in dudosos) + "\n",
        encoding="utf-8",
    )
    (EVAL / "coseno-aleatorio.json").write_text(
        json.dumps(
            {
                "n": len(muestras),
                "min": round(muestras[0], 4),
                "p50": round(muestras[len(muestras) // 2], 4),
                "p90": round(muestras[int(len(muestras) * 0.9)], 4),
                "max": round(muestras[-1], 4),
                "task_type_entidades": "RETRIEVAL_DOCUMENT",
                "task_type_alterno": "no medido en esta corrida: haría falta reembedir las entidades",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (EVAL / "entidades-revision.json").write_text(
        json.dumps({"largas": largas, "pronombres": pronombres}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"pares {len(dudosos)} largas {len(largas)} pronombres {len(pronombres)} p50 {muestras[len(muestras)//2]:.3f}")


if __name__ == "__main__":
    main()
