"""Buscar en el manual y leer la teoría de un tema. Contrato en PLAN/2-CONTRATOS.md (`buscar_manual`).

buscar(duda): la duda, ya clara y completa, se embebe tal cual con RP.recuperar (la búsqueda por embeddings de
siempre; este es el único lugar de tutor/ que la llama). Quedan las páginas sobre el piso de parecido del índice. Un
ejercicio cede su lugar a la mejor página de teoría de su tema que haya llegado; si no llegó ninguna, se queda. Así
ningún tema que apareció se queda sin página. Cada búsqueda empieza de cero: no se mezcla con otras.

teoria_de(temas): las páginas de teoría de esos temas, en el orden del manual.
"""
from __future__ import annotations

import json

import config
import error_proveedor
import responder_pluma as RP
import temas_manual

META = RP.ROOT / "extraido" / "embeddings-meta.json"
MAXIMO = 4      # páginas que recibe Luna
CANDIDATOS = 10  # páginas que se piden a la búsqueda antes de elegir
# calibrar_piso.py mide el piso con similitud de pasajes y la duda sin prefijo: solo vale con esa búsqueda.
CAMINO_DEL_PISO, PREFIJO_DEL_PISO = "dpr", False


class IndiceCaido(RuntimeError):
    """El índice, su piso o los embeddings de la duda no se pueden usar. Nunca se responde con una lista vacía."""


class TemaDesconocido(ValueError):
    """teoria_de recibió algo que no es una lista de temas del manual."""


def piso() -> float:
    """Piso de parecido de embeddings-meta.json, si vale para el modelo y la búsqueda con que se embebe la duda."""
    if config.CAMINO != CAMINO_DEL_PISO or bool(config.PREFIJO_EMBED) != PREFIJO_DEL_PISO:
        raise IndiceCaido(f"el piso se calibró con camino «{CAMINO_DEL_PISO}» y sin prefijo; hoy: camino "
                          f"«{config.CAMINO}», prefijo {config.PREFIJO_EMBED}")
    try:
        meta = json.loads(META.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise IndiceCaido(f"no pude leer {META.name}: {exc}") from exc
    if meta.get("modelo") != config.MODELO_EMBED:
        raise IndiceCaido(f"el piso es de «{meta.get('modelo')}» y la duda se embebe con «{config.MODELO_EMBED}»")
    valor = config.PISO or meta.get("piso")
    try:
        return float(valor)
    except (TypeError, ValueError) as exc:
        raise IndiceCaido(f"piso no válido ({'PLUMA_PISO' if config.PISO else META.name}): {valor!r}") from exc


def _corpus() -> dict:
    try:
        return RP.indice()["corpus"]
    except (OSError, ValueError, KeyError, RP.indice_meta.IndiceInvalido) as exc:
        raise IndiceCaido(f"índice del manual no disponible: {type(exc).__name__}: {exc}") from exc


def _tipo(pagina: int, tipos: dict[int, dict]) -> str:
    """teoria | ejercicio | lectura. El repaso son ejercicios."""
    tipo = tipos.get(pagina, {}).get("tipo", "")
    return "ejercicio" if tipo == "repaso" else tipo


def _pagina(fila: dict, tipos: dict[int, dict], parecido: float | None = None) -> dict:
    pagina = int(fila["page"])
    salida = {"id": fila["passage_id"] if "passage_id" in fila else fila["id"], "pagina": pagina,
              "titulo": RP.titulo_visible(fila.get("title")), "texto": fila.get("text") or "",
              "tipo": _tipo(pagina, tipos)}
    if parecido is not None:
        salida["parecido"] = round(float(parecido), 4)
    return salida


def _preferir_teoria(hallados: list[dict], tipos: dict[int, dict]) -> list[dict]:
    """Cada página que no es teoría toma el lugar de la mejor teoría de su tema que llegó, sin repetir, hasta 4."""
    mejor_teoria = {}
    for p in hallados:   # vienen del más parecido al menos
        if _tipo(int(p["page"]), tipos) == "teoria":
            mejor_teoria.setdefault(tipos[int(p["page"])]["tema"], p)
    elegidos, vistos = [], set()
    for p in hallados:
        tema = tipos.get(int(p["page"]), {}).get("tema")
        p = p if _tipo(int(p["page"]), tipos) == "teoria" else mejor_teoria.get(tema, p)
        if p["page"] not in vistos:
            vistos.add(p["page"])
            elegidos.append(p)
    return elegidos[:MAXIMO]


def buscar(duda: str) -> dict:
    """{"encontrado": True, "paginas": [{id, pagina, titulo, texto, tipo, parecido}]} (hasta 4) o {"encontrado": False}."""
    duda = (duda or "").strip()
    if not duda:
        return {"encontrado": False}
    minimo = piso()
    _corpus()   # carga el índice aquí para que su caída salga como IndiceCaido
    try:
        recuperados = RP.recuperar(duda, k=CANDIDATOS)
    except error_proveedor.ErrorProveedor as exc:   # límite, plazo o red al embeber la duda
        raise IndiceCaido(f"no se pudo embeber la duda ({exc.tipo}): {exc}") from exc
    hallados = [p for p in recuperados if float(p.get("score") or 0.0) >= minimo]
    if not hallados:
        return {"encontrado": False}
    tipos = temas_manual.paginas()
    return {"encontrado": True, "paginas": [_pagina(p, tipos, p.get("score")) for p in _preferir_teoria(hallados, tipos)]}


def teoria_de(temas: list[str]) -> list[dict]:
    """Las páginas de teoría de esos temas (ids de temas_manual), en el orden del manual: [{id, pagina, titulo,
    texto, tipo}]. Un tema que existe pero no tiene teoría (letras, repaso, textos) no aporta páginas."""
    if isinstance(temas, str) or not isinstance(temas, (list, tuple, set)):
        raise TemaDesconocido(f"teoria_de recibe una lista de temas, no {type(temas).__name__}: {temas!r}")
    tipos = temas_manual.paginas()
    conocidos = {d["tema"] for d in tipos.values()}
    faltan = [t for t in temas if t not in conocidos]
    if faltan:
        raise TemaDesconocido(f"temas que no están en el manual: {faltan}")
    buscados = set(temas)
    por_pagina = {int(f["page"]): f for f in _corpus().values()}
    return [_pagina(por_pagina[p], tipos) for p in sorted(por_pagina)
            if _tipo(p, tipos) == "teoria" and tipos[p]["tema"] in buscados]
