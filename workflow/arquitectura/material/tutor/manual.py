"""Buscar en el manual y leer la teoría de un tema. Contrato en PLAN/2-CONTRATOS.md (`buscar_manual`).

buscar(duda): la duda, ya clara y completa, se embebe tal cual con RP.recuperar (la búsqueda por embeddings de
siempre; este es el único lugar de tutor/ que la llama). Quedan las páginas sobre el piso de parecido del índice; un
ejercicio solo acompaña si la teoría de su tema no llegó. Cada búsqueda empieza de cero: no se mezcla con otras.

teoria_de(temas): las páginas de teoría de esos temas, en el orden del manual.
"""
from __future__ import annotations

import json

import config
import responder_pluma as RP
import temas_manual

META = RP.ROOT / "extraido" / "embeddings-meta.json"
MAXIMO = 4      # páginas que recibe Luna
CANDIDATOS = 10  # páginas que se piden a la búsqueda antes de filtrar


class IndiceCaido(RuntimeError):
    """El índice o su piso no se pueden usar. Nunca se responde con una lista vacía."""


def piso() -> float:
    """Piso de parecido de embeddings-meta.json, si es del mismo modelo con que se embebe la duda."""
    try:
        meta = json.loads(META.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise IndiceCaido(f"no pude leer {META.name}: {exc}") from exc
    if meta.get("modelo") != config.MODELO_EMBED:
        raise IndiceCaido(f"el piso es de «{meta.get('modelo')}» y la duda se embebe con «{config.MODELO_EMBED}»")
    valor = config.PISO or meta.get("piso")
    if valor is None:
        raise IndiceCaido(f"{META.name} no trae piso")
    return float(valor)


def _corpus() -> dict:
    try:
        return RP.indice()["corpus"]
    except (OSError, ValueError, KeyError, RP.indice_meta.IndiceInvalido) as exc:
        raise IndiceCaido(f"índice del manual no disponible: {type(exc).__name__}: {exc}") from exc


def _pagina(fila: dict, tipos: dict[int, dict], parecido: float | None = None) -> dict:
    pagina = int(fila["page"])
    salida = {"id": fila["passage_id"] if "passage_id" in fila else fila["id"], "pagina": pagina,
              "titulo": RP.titulo_visible(fila.get("title")), "texto": fila.get("text") or "",
              "tipo": tipos.get(pagina, {}).get("tipo", "")}
    if parecido is not None:
        salida["parecido"] = round(float(parecido), 4)
    return salida


def _preferir_teoria(hallados: list[dict], tipos: dict[int, dict]) -> list[dict]:
    """Quita los ejercicios (y demás páginas que no son teoría) cuyo tema ya trae una página de teoría."""
    datos = [tipos.get(int(p["page"]), {}) for p in hallados]
    con_teoria = {d.get("tema") for d in datos if d.get("tipo") == "teoria"}
    return [p for p, d in zip(hallados, datos) if d.get("tipo") == "teoria" or d.get("tema") not in con_teoria]


def buscar(duda: str) -> dict:
    """{"encontrado": True, "paginas": [{id, pagina, titulo, texto, tipo, parecido}]} (hasta 4) o {"encontrado": False}."""
    duda = (duda or "").strip()
    if not duda:
        return {"encontrado": False}
    minimo = piso()
    _corpus()   # carga el índice aquí para que su caída salga como IndiceCaido
    hallados = [p for p in RP.recuperar(duda, k=CANDIDATOS) if float(p.get("score") or 0.0) >= minimo]
    if not hallados:
        return {"encontrado": False}
    tipos = temas_manual.paginas()
    elegidos = _preferir_teoria(hallados, tipos)[:MAXIMO]
    return {"encontrado": True, "paginas": [_pagina(p, tipos, p.get("score")) for p in elegidos]}


def teoria_de(temas: list[str]) -> list[dict]:
    """Las páginas de teoría de esos temas, en el orden del manual: [{id, pagina, titulo, texto, tipo}]."""
    tipos = temas_manual.paginas()
    buscados = set(temas)
    por_pagina = {int(f["page"]): f for f in _corpus().values()}
    return [_pagina(por_pagina[p], tipos) for p in sorted(por_pagina)
            if tipos.get(p, {}).get("tipo") == "teoria" and tipos[p]["tema"] in buscados]
