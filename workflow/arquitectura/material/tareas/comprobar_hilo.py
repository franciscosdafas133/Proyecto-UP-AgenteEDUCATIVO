#!/usr/bin/env python3
"""Los casos de varios turnos conservan el pasaje del ancla en el chat real."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import responder_pluma as rp
from correr_ppr import unit
from evaluar import CACHE_VEC, leer_json, texto_embed
from vectores_pregunta import PASAJE

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "eval" / "preguntas-v1.jsonl"


def recuperar_cache(pregunta: str, base: dict, cache: dict) -> list[dict]:
    clave = hashlib.sha256(texto_embed(pregunta, PASAJE, True).encode()).hexdigest()
    if clave not in cache:
        raise SystemExit(f"falta el vector: {pregunta[:50]}")
    dense = base["pmatrix"] @ unit(np.asarray(cache[clave], dtype=np.float32))
    orden = [base["passage_ids"][int(j)] for j in np.argsort(-dense)]
    puntajes = {base["passage_ids"][int(j)]: float(dense[int(j)]) for j in range(len(base["passage_ids"]))}
    return rp.cupo(base["corpus"], orden, puntajes)


def pasajes_hilo_cache(mensajes: list[dict], base: dict, cache: dict) -> list[dict]:
    usuarios = [m["content"] for m in mensajes if m.get("role") == "user"]
    ancla = rp.ancla_del_hilo(usuarios)
    anclados = recuperar_cache(ancla, base, cache)
    if usuarios[-1] == ancla:
        return anclados
    extra = recuperar_cache(usuarios[-1], base, cache)
    salida = list(anclados[:3])
    paginas = {p["page"] for p in salida}
    for grupo in (extra, anclados[3:]):
        for pasaje in grupo:
            if len(salida) >= 5:
                return salida
            if pasaje["page"] in paginas:
                continue
            salida.append(pasaje)
            paginas.add(pasaje["page"])
    return salida


def main() -> None:
    assert rp.es_seguimiento("Ya van dos intentos. Explícame la solución.")
    assert rp.es_seguimiento("¿Y la palabra bastante?")
    assert not rp.es_seguimiento("¿Qué es un adverbio?")
    base = rp.indice()
    cache = leer_json(CACHE_VEC)
    filas = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    varios = [f for f in filas if f.get("tipo") == "varios_turnos"]
    assert len(varios) >= 5
    for fila in varios:
        got = pasajes_hilo_cache(fila["mensajes"], base, cache)
        ids = {p["passage_id"] for p in got}
        assert set(fila["soporte"]) & ids, (fila["id"], fila["soporte"], ids)
    print(f"hilo {len(varios)} anclas ok")


if __name__ == "__main__":
    main()
