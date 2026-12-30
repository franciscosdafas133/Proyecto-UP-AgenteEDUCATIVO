"""Una lectura de un texto largo, hecha de a pocas oraciones (todas a la vez) y juntada como si fuera una sola.

29/12: en un párrafo de 5 oraciones la lectura entera encontraba ~80 % de los errores (se le escapaban una tilde y
comas); en textos cortos, casi todo. La IA reparte su atención en un texto largo: de a pocas oraciones, cada una
recibe la misma atención que una oración suelta. El MANUAL es el mismo en cada parte (queda en la caché).

Las oraciones van enteras: una oración con comas que pegan ideas sigue siendo una sola (revisar.oraciones corta
solo entre oraciones), así que ningún error queda partido. Las posiciones y el número de oración de cada error se
llevan al texto completo. Si una parte falla, la lectura cuenta como incompleta: lo que vio el resto vale, pero
nunca se dirá «bien escrito» (un dudoso de más lo impide).
"""
from __future__ import annotations

import contextvars
from concurrent.futures import ThreadPoolExecutor

GRUPO = 2   # oraciones por parte


def leer(texto: str, fecha, leer_uno) -> dict:
    """La lectura de `texto` (forma de leer.leer). Con más de GRUPO oraciones, por partes; si no, entera."""
    from tutor.revisar import oraciones
    partes = oraciones(texto)
    if len(partes) <= GRUPO:
        return leer_uno(texto, fecha)
    grupos = [partes[i:i + GRUPO] for i in range(0, len(partes), GRUPO)]
    with ThreadPoolExecutor(max_workers=len(grupos)) as hilos:
        lecturas = list(hilos.map(lambda g: contextvars.copy_context().run(_una_parte, texto, g, fecha, leer_uno),
                                  grupos))
    return _juntar(lecturas)


def _una_parte(texto: str, grupo: list[dict], fecha, leer_uno) -> dict:
    desde, hasta = grupo[0]["inicio"], grupo[-1]["fin"]
    lectura = leer_uno(texto[desde:hasta], fecha)
    for error in lectura.get("errores") or []:
        if isinstance(error.get("oracion"), int):
            error["oracion"] += grupo[0]["n"] - 1
        for campo in ("inicio", "fin"):
            if isinstance(error.get(campo), int):
                error[campo] += desde
    return lectura


def _juntar(lecturas: list[dict]) -> dict:
    if any(x.get("sin_temas_vistos") for x in lecturas):
        return {"sin_temas_vistos": True}
    buenas = [x for x in lecturas if isinstance(x.get("errores"), list)]
    if not buenas:
        fallidas = [x for x in lecturas if x.get("no_se_pudo")]
        return {"no_se_pudo": True, "motivo": "; ".join(str(x.get("motivo", "")) for x in fallidas)[:300],
                "por_tiempo": any(x.get("por_tiempo") for x in fallidas)}
    faltan = len(lecturas) - len(buenas)
    return {"errores": [e for x in buenas for e in x["errores"]],
            "dudosos": sum(int(x.get("dudosos") or 0) for x in buenas) + faltan,
            "temas": buenas[0].get("temas", [])}
