#!/usr/bin/env python3
"""Los casos de varios turnos conservan el pasaje del ancla; la política usa el turno."""

import hashlib
import json
from unittest.mock import patch
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as _config_flujo  # noqa: E402
_config_flujo.FLUJO = "main"  # Prueba el camino de main; el flujo nuevo está en comprobar_flujo_nuevo.py.

import responder_pluma as rp
from correr_ppr import unit
from evaluar import CACHE_VEC, leer_json, texto_embed
from pedagogia import decidir_conducta
from vectores_pregunta import PASAJE

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "eval" / "preguntas-v1.jsonl"

SEGUIMIENTOS = [
    "Explícame la solución.",
    "Explícamelo.",
    "Explícame mejor.",
    "Explícame por qué está mal.",
    "Y qué es eso del sujeto?",
    "¿Y qué es lo siguiente que debo corregir?",
    "¿Y qué es lo que está mal?",
    "Ya van dos intentos. Explícame la solución.",
]

CAMBIOS_TEMA = [
    "¿Y qué es la fotosíntesis?",
    "¿Y la fotosíntesis?",
    "Explícame la fotosíntesis",
    "¿Y cómo funciona la fotosíntesis?",
    "¿Y cuál es la capital de Francia?",
    "Ahora háblame de la Revolución francesa",
    "¿Y qué significa ósmosis?",
    "¿Qué es lo que hace la clorofila?",
    "¿Y qué es lo que pasó en la Revolución francesa?",
    "Explícame qué es una integral",
]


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


def prueba_e11_un_embedding_por_texto() -> None:
    """E11: dentro de una petición, el mismo texto se busca una sola vez. Dos turnos nuevos = 2 llamadas."""
    llamadas: list[list[str]] = []
    rng = np.random.default_rng(0)
    guardados = {n: getattr(rp, n) for n in ("embeber", "token", "pedir_flujo", "hablar", "generar")}

    def embeber_falso(textos):
        # Desde el 18/12 los vectores de pregunta salen de rp.embeber (OpenAI o Google), no de embed_query.
        llamadas.append(list(textos))
        return [list(rng.standard_normal(rp.config.DIMENSIONES)) for _ in textos]

    texto = "Un adverbio modifica al verbo, al adjetivo o a otro adverbio, según el material del curso. [P1]"
    try:
        rp.embeber = embeber_falso
        rp.token = lambda: "x"
        rp.pedir_flujo = lambda body: iter([{"text": texto}, {"fin": "STOP"}])
        rp.hablar = lambda *a, **k: texto
        rp.generar = lambda *a, **k: '{"errores": []}'
        mensajes = [{"role": "user", "content": "¿Qué es un adverbio?"}]
        list(rp.fluir({"messages": mensajes}))
        mensajes += [{"role": "assistant", "content": texto}, {"role": "user", "content": "¿Qué es un sustantivo?"}]
        list(rp.fluir({"messages": mensajes}))
    finally:
        for nombre, valor in guardados.items():
            setattr(rp, nombre, valor)
    assert len(llamadas) == 2, f"{len(llamadas)} llamadas: {llamadas}"


PRUEBAS_DOCENTE = [prueba_e11_un_embedding_por_texto]


@patch.object(rp, "consulta_rae", return_value="")
def main(_rae) -> None:
    for prueba in PRUEBAS_DOCENTE:
        prueba()
    for t in SEGUIMIENTOS:
        assert rp.es_seguimiento(t), t
    for t in CAMBIOS_TEMA:
        assert not rp.es_seguimiento(t), t
    assert rp.es_seguimiento("¿Y la palabra bastante?")
    assert rp.es_seguimiento("Creo que es la lluvia.")
    assert not rp.es_seguimiento("¿Qué es un adverbio?")

    # Política sin red: soporte propio del turno (recuperar simulado).
    original_rec = rp.recuperar
    original_hab = rp.hablar
    try:
        rp.recuperar = lambda q: [
            {
                "passage_id": f"p{i}",
                "page": (i if "adverbio" in q.casefold() or "tilde" in q.casefold() or "condor" in q.casefold() else 100 + i),
                "title": "T",
                "text": "x",
                "score": (0.75 if "adverbio" in q.casefold() or "tilde" in q.casefold() or "condor" in q.casefold() else 0.55)
                - i * 0.01,
            }
            for i in range(5)
        ]
        rp.hablar = lambda c, p, u, t, instrucciones="": (
            (re.search(r"Política de este turno:\s*([^\.\n]+)", instrucciones) or [None, "?"])[1]
            + f" pasajes={len(p)}"
        )

        ancla = "¿Qué es un adverbio?"
        for s in CAMBIOS_TEMA:
            m = [{"role": "user", "content": ancla}, {"role": "user", "content": s}]
            mezclados = rp.pasajes_del_hilo(m)
            soporte, materiales = rp.soporte_para_politica(m, mezclados)
            pol = decidir_conducta(m, soporte)
            assert pol == "no_tengo_soporte", (s, pol, soporte)
            assert soporte is False
            texto = rp.redactar(m, mezclados)
            assert rp.FRASE_SIN_SOPORTE in texto and "Fuente: ninguna." in texto, texto

        ejercicio = "Revisa si la tilde está bien en: El condor."
        for s in (
            "Explícame la solución.",
            "Explícamelo.",
            "Explícame mejor.",
            "¿Y qué es lo que está mal?",
            "Y qué es eso del sujeto?",
            "¿Y qué es lo siguiente que debo corregir?",
        ):
            m = [{"role": "user", "content": ejercicio}, {"role": "user", "content": s}]
            assert rp.ancla_del_hilo([ejercicio, s]) == ejercicio, s
            mezclados = rp.pasajes_del_hilo(m)
            soporte, _ = rp.soporte_para_politica(m, mezclados)
            assert soporte is True, s
            assert any(p["page"] < 100 for p in mezclados), (s, mezclados)
    finally:
        rp.recuperar = original_rec
        rp.hablar = original_hab

    # Etiqueta con pasajes no llega al alumno.
    P = [{"passage_id": "p1", "page": 12, "title": "T", "text": "x", "score": 0.8}]
    m0 = [{"role": "user", "content": "¿Cuál es la capital de Francia?"}]
    try:
        for s in (
            "no_tengo_soporte.",
            "**no_tengo_soporte**",
            "[SIN_SOPORTE] no_tengo_soporte.",
            "Política de este turno: explicar.",
            "explicar",
            "Te explico.\nPolítica de este turno: pista.",
        ):
            rp.hablar = lambda c, pp, u, t, *_, s=s: s
            for pasajes in ([], P):
                cuerpo = rp.redactar(m0, pasajes).split("Fuente:")[0].strip()
                assert "política de este turno" not in cuerpo.casefold(), (s, pasajes, cuerpo)
                assert cuerpo.casefold().strip("*_ .") not in {
                    "no_tengo_soporte",
                    "explicar",
                    "pista",
                    "sin_soporte",
                }, (s, pasajes, cuerpo)
    finally:
        rp.hablar = original_hab

    base = rp.indice()
    cache = leer_json(CACHE_VEC)
    filas = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    varios = [f for f in filas if f.get("tipo") == "varios_turnos"]
    assert len(varios) >= 5
    if len(next(iter(cache.values()), [])) != base["pmatrix"].shape[1]:
        # Los vectores de pregunta guardados son del índice de Gemini: con el de OpenAI no se comparan (indice_actual.py).
        print(f"hilo: SALTA la parte de anclas — vectores guardados de otra dimensión · {len(SEGUIMIENTOS)} seg · "
              f"{len(CAMBIOS_TEMA)} tema")
        return
    for fila in varios:
        got = pasajes_hilo_cache(fila["mensajes"], base, cache)
        ids = {p["passage_id"] for p in got}
        assert set(fila["soporte"]) & ids, (fila["id"], fila["soporte"], ids)
    print(f"hilo {len(varios)} anclas ok · {len(SEGUIMIENTOS)} seg · {len(CAMBIOS_TEMA)} tema")


if __name__ == "__main__":
    main()
