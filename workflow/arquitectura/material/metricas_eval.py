"""Métricas puras de la fase 2: recuperación, recorte por página y F1 de la respuesta."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter


def tokens(texto: str) -> list[str]:
    limpio = unicodedata.normalize("NFKC", texto).casefold()
    limpio = re.sub(r"[^\w\s]", " ", limpio, flags=re.UNICODE)
    return [t for t in limpio.split() if t]


def texto_plano(texto: str) -> str:
    return " ".join(tokens(texto))


def contiene_cita(cita: str, respuesta: str) -> bool:
    plana = texto_plano(cita)
    return bool(plana) and plana in texto_plano(respuesta)


def recall_cita(cita: str, respuesta: str) -> float:
    esperados = tokens(cita)
    if not esperados:
        return 1.0
    dichos = Counter(tokens(respuesta))
    cuenta = Counter(esperados)
    aciertos = sum(min(cuenta[token], dichos[token]) for token in cuenta)
    return aciertos / len(esperados)


def acierto_respuesta(cita: str, respuesta: str) -> bool:
    """La contención literal cuenta. El F1 no castiga una respuesta más larga."""

    if contiene_cita(cita, respuesta):
        return True
    if recall_cita(cita, respuesta) >= 0.8:
        return True
    return f1_normalizado(cita, respuesta) >= 0.5


def f1_normalizado(cita: str, respuesta: str) -> float:
    """F1 de bolsas de palabras, sin puntuación ni mayúsculas."""

    esperados = tokens(cita)
    dichos = tokens(respuesta)
    if not esperados and not dichos:
        return 1.0
    if not esperados or not dichos:
        return 0.0
    cuenta_esp = Counter(esperados)
    cuenta_resp = Counter(dichos)
    solape = sum((cuenta_esp & cuenta_resp).values())
    if solape == 0:
        return 0.0
    precision = solape / sum(cuenta_resp.values())
    cobertura = solape / sum(cuenta_esp.values())
    return 2 * precision * cobertura / (precision + cobertura)


def ids_de(ranking: list[dict]) -> list[str]:
    return [row["passage_id"] for row in ranking]


def hit_primero(ranking_ids: list[str], soporte: list[str]) -> bool | None:
    if not soporte:
        return None
    return bool(ranking_ids) and ranking_ids[0] in set(soporte)


def recall_en(ranking_ids: list[str], soporte: list[str], k: int) -> float | None:
    if not soporte:
        return None
    hallados = set(ranking_ids[:k]) & set(soporte)
    return len(hallados) / len(soporte)


def cobertura_todos(ranking_ids: list[str], soporte: list[str], k: int) -> bool | None:
    if not soporte:
        return None
    return set(soporte) <= set(ranking_ids[:k])


def recortar_paginas(ranking: list[dict], paginas: dict[str, int], k: int = 5, llenar: bool = False) -> list[dict]:
    """Quita páginas repetidas.

    `llenar` falso: solo mira los k primeros y puede devolver menos de k.
    `llenar` verdadero: sigue el ranking hasta completar k páginas distintas.
    """

    fuente = ranking if llenar else ranking[:k]
    vistos: list[dict] = []
    usadas: set[int] = set()
    for row in fuente:
        pid = row["passage_id"]
        pagina = int(paginas[pid])
        if pagina in usadas:
            continue
        usadas.add(pagina)
        vistos.append({**row, "page": pagina})
        if len(vistos) == k:
            break
    return vistos


def resumir(filas: list[dict], conjunto: str | None = None) -> dict:
    """Promedia hit, recall y cobertura. Las preguntas sin soporte no entran."""

    elegidas = [f for f in filas if conjunto is None or f.get("conjunto") == conjunto]
    con_soporte = [f for f in elegidas if f.get("soporte")]

    def media(clave: str) -> float | None:
        vals = [f[clave] for f in con_soporte if f.get(clave) is not None]
        if not vals:
            return None
        return sum(vals) / len(vals)

    def cuenta(clave: str) -> int:
        return sum(1 for f in con_soporte if f.get(clave) is True)

    return {
        "n": len(elegidas),
        "con_soporte": len(con_soporte),
        "hit1": media("hit1"),
        "recall_2": media("recall_2"),
        "recall_5": media("recall_5"),
        "recall_10": media("recall_10"),
        "cobertura_top5": cuenta("cobertura_top5"),
        "cobertura_recorte": cuenta("cobertura_recorte"),
        "usa_grafo": sum(1 for f in elegidas if f.get("usa_grafo")),
        "latencia_ms_media": media("latencia_ms"),
    }
