#!/usr/bin/env python3
"""Pruebas sin red del conjunto, del F1, del recorte y del PageRank de igraph."""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from filtro_variantes import coincidencia_cercana, coincidencia_exacta, por_ids
from metricas_eval import cobertura_todos, f1_normalizado, recall_en, recortar_paginas
from motor_busqueda import min_max, pagerank_igraph

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "eval" / "preguntas-v1.jsonl"
PASAJES = ROOT / "extraido" / "pasajes.jsonl"


def test_conjunto() -> None:
    filas = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(filas) >= 30
    ids = [row["id"] for row in filas]
    assert len(ids) == len(set(ids))
    dos = [row for row in filas if len(row["soporte"]) >= 2]
    assert len(dos) >= 5
    assert sum(1 for row in filas if row["tipo"] == "varios_turnos") >= 4
    assert sum(1 for row in filas if row["sin_soporte"]) >= 4
    conductas = {"explicar", "pista", "explicar_solucion", "no_tengo_soporte"}
    textos = {
        json.loads(ln)["id"]: json.loads(ln)["text"]
        for ln in PASAJES.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    for row in filas:
        assert row["conducta_esperada"] in conductas
        if row["sin_soporte"]:
            assert row["soporte"] == []
            assert row["conducta_esperada"] == "no_tengo_soporte"
        for pid, ancla in row["anclas"].items():
            assert ancla.casefold() in textos[pid].casefold()
    print(f"preguntas {len(filas)} con dos pasajes {len(dos)}")


def test_f1() -> None:
    assert f1_normalizado("un solo verbo conjugado", "Tiene un solo verbo, conjugado.") > 0.6
    assert f1_normalizado("fotosíntesis de las plantas", "Eso no está en el material del curso.") < 0.2
    assert f1_normalizado("el, verbo.", "el verbo") == 1.0


def test_recorte() -> None:
    ranking = [
        {"passage_id": "a", "score": 5},
        {"passage_id": "a2", "score": 4},
        {"passage_id": "b", "score": 3},
        {"passage_id": "c", "score": 2},
        {"passage_id": "d", "score": 1},
        {"passage_id": "e", "score": 0.5},
    ]
    paginas = {"a": 1, "a2": 1, "b": 2, "c": 3, "d": 4, "e": 5}
    corto = recortar_paginas(ranking, paginas, k=5, llenar=False)
    lleno = recortar_paginas(ranking, paginas, k=5, llenar=True)
    assert [row["passage_id"] for row in corto] == ["a", "b", "c", "d"]
    assert [row["passage_id"] for row in lleno] == ["a", "b", "c", "d", "e"]
    assert corto[0]["passage_id"] == "a"
    ids = [row["passage_id"] for row in ranking]
    assert recall_en(ids, ["a", "e"], 5) == 0.5
    assert cobertura_todos(ids, ["a", "b"], 5) is True
    assert cobertura_todos([row["passage_id"] for row in corto], ["a", "e"], 5) is False


def test_minmax_y_filtro() -> None:
    assert np.allclose(min_max(np.asarray([2.0, 4.0, 6.0])), [0.0, 0.5, 1.0])
    assert np.allclose(min_max(np.asarray([3.0, 3.0])), [1.0, 1.0])
    candidatos = [
        {"fact_id": "f1", "triple": ["El verbo", "es", "núcleo"], "score": 0.9},
        {"fact_id": "f2", "triple": ["La coma", "separa", "vocativos"], "score": 0.2},
    ]
    exacto = coincidencia_exacta([["el verbo", "es", "núcleo"]], candidatos)
    assert [row["fact_id"] for row in exacto] == ["f1"]
    assert coincidencia_exacta([["el verbo", "equivale a", "núcleo"]], candidatos) == []
    cerca = coincidencia_cercana([["El verbo", "es", "nucleo"]], candidatos)
    assert [row["fact_id"] for row in cerca] == ["f1"]
    assert [row["fact_id"] for row in por_ids([1, 9, 1], candidatos)] == ["f2"]
    assert por_ids(["0"], candidatos) == []


def test_pagerank_igraph() -> None:
    reset = np.asarray([1.0, 0.0, 0.0])
    puntajes = pagerank_igraph(3, [(0, 1, 1.0), (1, 2, 1.0)], reset)
    assert puntajes.shape == (3,)
    assert float(puntajes[0]) > float(puntajes[2])
    otra = pagerank_igraph(3, [(0, 1, 1.0), (1, 2, 1.0)], reset)
    assert np.allclose(puntajes, otra)


def main() -> None:
    test_conjunto()
    test_f1()
    test_recorte()
    test_minmax_y_filtro()
    test_pagerank_igraph()
    print("comprobar_eval ok")


if __name__ == "__main__":
    main()
