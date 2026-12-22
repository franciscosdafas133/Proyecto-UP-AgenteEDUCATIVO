#!/usr/bin/env python3
"""El umbral de soporte separa las preguntas fuera de las que tienen material."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
import responder_pluma as rp
from correr_ppr import unit
from evaluar import CACHE_VEC, leer_json, texto_embed
from vectores_pregunta import PASAJE

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "extraido" / "eval"


def max_coseno(pregunta: str, base: dict, cache: dict) -> float:
    clave = hashlib.sha256(texto_embed(pregunta, PASAJE, True).encode()).hexdigest()
    if clave not in cache:
        raise SystemExit(f"falta el vector en caché: {pregunta[:40]}")
    dense = base["pmatrix"] @ unit(np.asarray(cache[clave], dtype=np.float32))
    return float(dense.max())


def main() -> None:
    base = rp.indice()
    cache = leer_json(CACHE_VEC)
    filas = []
    for nombre in ("preguntas-v1.jsonl", "preguntas-v2.jsonl"):
        for ln in (EVAL / nombre).read_text(encoding="utf-8").splitlines():
            if ln.strip():
                filas.append(json.loads(ln))
    fuera = [f for f in filas if f.get("sin_soporte")]
    dentro = [f for f in filas if not f.get("sin_soporte") and f.get("soporte")]
    assert fuera and dentro
    scores_fuera = [(f["id"], max_coseno(f["consulta"], base, cache)) for f in fuera]
    scores_dentro = [(f["id"], max_coseno(f["consulta"], base, cache)) for f in dentro]
    assert max(s for _, s in scores_fuera) < config.UMBRAL_SOPORTE, scores_fuera
    assert min(s for _, s in scores_dentro) >= config.UMBRAL_SOPORTE, scores_dentro
    for _, score in scores_fuera:
        assert not rp.hay_soporte([{"score": score}])
    for _, score in scores_dentro:
        assert rp.hay_soporte([{"score": score}])
    print(
        f"soporte umbral={config.UMBRAL_SOPORTE} "
        f"fuera_max={max(s for _, s in scores_fuera):.3f} "
        f"dentro_min={min(s for _, s in scores_dentro):.3f}"
    )


if __name__ == "__main__":
    import indice_actual
    _cache = leer_json(CACHE_VEC)
    indice_actual.saltar_si_dimension("comprobar_soporte", len(next(iter(_cache.values()), [])))
    main()
